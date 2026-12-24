#!/usr/bin/env python3
"""Merge one pull request, only when every merge rule holds on the exact commit named.

    merge-pr <owner/repo> <number> <head-sha>

Prints `merged <sha>` and exits 0 only when the pull request was merged. Otherwise prints one
`refused:` line per broken rule and exits 1. A rule that can't be read counts as broken. When the merge
call was sent but its result can't be learned, prints `unknown:` and exits 3: look at the pull request
before doing anything else.

Install a copy outside every checkout, with its settings in ~/.config/merge-pr.json, and keep both
unwritable by agents: whoever can edit them can change the rules. The settings hold one entry per
repository, and a repository without an entry is refused:

    {"acme/billing": {
        "service": "github",
        "base": "main",
        "authors": ["the login agents open pull requests with"],
        "checks": ["test"],
        "reviewer": {"login": "chatgpt-codex-connector[bot]",
                     "clean": "Codex Review: Didn't find any major issues"},
        "human_only": ["AGENTS.md", "*.tf", "/.github/"]}}

`human_only` holds files and folders, spelled as in CODEOWNERS but without the owners. A name with no
slash before its end is covered at any depth and may use `*`. Anything else is a path from the
repository's root, without `*`.

The reviewer must post from an account the agent doesn't use. Its latest comment or review must have a
line that starts with `clean`, and must name the commit it reviewed (10 characters or more) and no other.
Any other word of 7 or more hex digits counts as another commit, also a run ID in a link. An edited
comment is refused; GitHub's REST answer doesn't show that a review was edited.

A required check counts as pending while any workflow run on the commit is unfinished, also one that never
has that check: until it ends, it may still bring a check with the same name. When the last run of a workflow and
event ended badly and none of its checks shows a failure, the run itself is refused.

The rules below know nothing about a git service. Everything service-specific is in one class with
read() and merge(), listed in SERVICES.

It is a guard against habit, not a security boundary: an agent's own login may be able to merge too.
"""
import json, os, re, subprocess, sys
from dataclasses import dataclass, field
from fnmatch import fnmatchcase
from urllib.parse import quote

EXIT_MERGED, EXIT_REFUSED, EXIT_USAGE, EXIT_UNKNOWN = 0, 1, 2, 3
SETTINGS = "~/.config/merge-pr.json"
TIMEOUT_SECONDS = 60
MIN_SHA_PREFIX = 10   # Codex shortens the reviewed commit to 10 characters
COMMIT_WORD = re.compile(r"\b(?=[a-f]*[0-9])[0-9a-f]{7,40}\b")   # needs a digit, so "defaced" isn't one
BLOCKED_TITLE = re.compile(r"\bWIP\b|\bDO NOT MERGE\b|^\s*\[?DRAFT\b[\]:]", re.I)


class Unreadable(Exception):
    """Something a rule needs could not be read, so the pull request can't be merged."""


class OutcomeUnknown(Exception):
    """The merge call was sent, and whether it merged can't be learned."""


@dataclass
class Statement:
    """One comment or review."""
    login: str
    text: str
    commit: str = ""       # the commit the service attached to it, if any
    edited: bool = False   # anyone who can write to the repository may be able to edit another's comment


@dataclass
class PullRequest:
    """What the rules need to know, in no service's terms."""
    is_open: bool
    draft: bool
    title: str
    body: str
    author: str
    base: str
    head: str
    contains_base_tip: bool
    unfinished_runs: list  # "name (status)" of each CI run on the head that has not ended: checks may still change
    unresolved_threads: int
    files: list = field(default_factory=list)              # every changed path, plus a renamed file's old path
    checks: dict = field(default_factory=dict)             # name -> "success", "pending", "failed" or "skipped"
    reruns: dict = field(default_factory=dict)             # failed check -> the unfinished runs that may replace it
    failed_runs: list = field(default_factory=list)        # "name (ending)" of each bad run that shows no failed check
    statements: list = field(default_factory=list)         # oldest first
    changes_requested: list = field(default_factory=list)  # logins whose latest review requests changes


# Rules. Each yields a reason to refuse, and yields nothing when it holds.

def state_rule(pr, settings, sha):
    if not pr.is_open:
        yield "the pull request is not open"
    if pr.draft:
        yield "the pull request is a draft"
    if BLOCKED_TITLE.search(pr.title):
        yield f"the title marks it as not ready: {pr.title}"
    if pr.author not in settings["authors"]:
        yield f"it was opened by {pr.author}, who is not in authors"
    if pr.base != settings["base"]:
        yield f"it targets {pr.base}, not {settings['base']}"


def head_rule(pr, settings, sha):
    if pr.head != sha:
        yield f"the head is now {pr.head}, not {sha}; check the new commits first"
    if not pr.contains_base_tip:
        yield f"the branch is behind {pr.base}; rebase it"


def checks_rule(pr, settings, sha):
    def rerun(name):
        return f"; a rerun has not finished: {', '.join(pr.reruns[name])}" if name in pr.reruns else ""

    for name in settings["checks"]:
        state = pr.checks.get(name, "missing")
        if pr.unfinished_runs and state in ("success", "missing", "pending"):
            state = f"pending; unfinished CI runs on this commit: {', '.join(pr.unfinished_runs)}"
        if state != "success":
            yield f"required check {name} is {state}{rerun(name)}"
    for name, state in sorted(pr.checks.items()):
        if state == "failed" and name not in settings["checks"]:
            yield f"check {name} failed{rerun(name)}"
    for run in pr.failed_runs:
        yield f"a CI run on this commit ended without a result: {run}"


def reviewed_only(statement, sha):
    """True when the text names `sha`, and nothing points at another commit. The commit the service attached
    is not enough: GitHub fills in the newest one when a reviewer leaves it out, even if it read an older one."""
    words = COMMIT_WORD.findall(statement.text)
    named = any(len(w) >= MIN_SHA_PREFIX for w in words)
    return named and statement.commit in ("", sha) and all(sha.startswith(w) for w in words)


def review_rule(pr, settings, sha):
    login, clean = settings["reviewer"]["login"], settings["reviewer"]["clean"]
    if login == pr.author:
        yield f"the reviewer {login} also opened the pull request"
    # Only its latest word counts, so anything it says after a clean verdict blocks until a new review.
    latest = next((s for s in reversed(pr.statements) if s.login == login), None)
    if latest is None:
        yield f"{login} has not reviewed it"
    elif not reviewed_only(latest, sha):
        yield f"the latest word from {login} does not name {sha} as the only commit; ask for a new review"
    elif not any(line.strip().startswith(clean) for line in latest.text.splitlines()):
        yield f"the latest review by {login} is not clean"
    elif latest.edited:
        yield f"the latest review by {login} was edited after it was posted; ask for a new review"
    for who in pr.changes_requested:
        yield f"{who} requested changes"
    if pr.unresolved_threads:
        yield f"{pr.unresolved_threads} unresolved review thread(s)"


def covers(entry, path):
    """An entry with no slash before its end names a file or folder anywhere; any other is a path from the root."""
    name = entry.rstrip("/")
    if "/" not in name:
        return any(fnmatchcase(part, name) for part in path.split("/"))
    return (path + "/").startswith(name.lstrip("/") + "/")


def human_only_rule(pr, settings, sha):
    for path in sorted(set(pr.files)):
        if any(covers(entry, path) for entry in settings["human_only"]):
            yield f"{path} is a human-only path; a person has to merge this"


RULES = (state_rule, head_rule, checks_rule, review_rule, human_only_rule)


def refusals(pr, settings, sha):
    return [reason for rule in RULES for reason in rule(pr, settings, sha)]


def summary_paragraph(body):
    """First paragraph under the Summary heading, which becomes the squash commit's body."""
    text = re.sub(r"<!--.*?-->", "", body.replace("\r\n", "\n"), flags=re.S)
    section = re.search(r"^##[ \t]+Summary[ \t]*\n(.*?)(?=^#{1,2} |\Z)", text, flags=re.S | re.M)
    paragraph = section.group(1).strip().split("\n\n")[0].strip() if section else ""
    if not paragraph:
        raise Unreadable("the description has no paragraph under `## Summary` to use as the commit body")
    return paragraph


# Services

class GitHub:
    """Reads and merges through the signed-in `gh`."""
    CHECK_STATES = {"success": "success", "neutral": "skipped", "skipped": "skipped"}
    WORST_LAST = ("success", "skipped", "pending", "failed")
    THREADS = """query($owner: String!, $name: String!, $number: Int!, $endCursor: String) {
      repository(owner: $owner, name: $name) { pullRequest(number: $number) {
        reviewThreads(first: 100, after: $endCursor) {
          nodes { isResolved } pageInfo { hasNextPage endCursor } } } } }"""

    def api(self, *args):
        cmd = ["gh", "api", "--hostname", "github.com", *args]
        try:
            res = subprocess.run(cmd, capture_output=True, text=True, timeout=TIMEOUT_SECONDS)
        except subprocess.TimeoutExpired:   # its text holds the whole command, so don't pass it on
            raise Unreadable(f"GitHub call failed: no answer in {TIMEOUT_SECONDS} seconds")
        except OSError as e:
            raise Unreadable(f"GitHub call failed: {e}")
        if res.returncode != 0:
            raise Unreadable(f"GitHub call failed: {res.stderr.strip() or res.stdout.strip()}")
        return json.loads(res.stdout)

    def pages(self, path, key=None):
        """Every item of a paged list. `key` names the list when a page is an object with a total_count."""
        pages = self.api("--paginate", "--slurp", f"{path}{'&' if '?' in path else '?'}per_page=100")
        if key is None:
            return [item for page in pages for item in page]
        items = [item for page in pages for item in page[key]]
        if len(items) < pages[0]["total_count"]:
            raise Unreadable(f"GitHub returned {len(items)} of {pages[0]['total_count']} {key}")
        return items

    def read(self, repo, number):
        root = f"repos/{repo}"
        pr = self.api(f"{root}/pulls/{number}")
        head, base = pr["head"]["sha"], pr["base"]["ref"]
        files = self.pages(f"{root}/pulls/{number}/files")
        if len(files) != pr["changed_files"]:   # GitHub stops listing files on very large pull requests
            raise Unreadable(f"GitHub listed {len(files)} of {pr['changed_files']} changed files")
        reviews = self.pages(f"{root}/pulls/{number}/reviews")
        comparison = self.api(f"{root}/compare/{quote(base, safe='')}...{head}")
        unresolved_threads = self.unresolved_threads(repo, number)
        # Right before the check runs: a run that starts between the two reads is missed. Never after them: a run
        # that fails in between would count as finished, with its failed check not in the list.
        workflow_runs = self.pages(f"{root}/actions/runs?head_sha={head}", "workflow_runs")
        checks, reruns, failed_suites = self.checks(root, head, workflow_runs)
        return PullRequest(
            is_open=pr["state"] == "open", draft=pr["draft"], title=pr["title"], body=pr["body"] or "",
            author=pr["user"]["login"], base=base, head=head,
            contains_base_tip=comparison["behind_by"] == 0,
            unfinished_runs=self.unfinished(workflow_runs),
            unresolved_threads=unresolved_threads,
            files=[f[k] for f in files for k in ("filename", "previous_filename") if f.get(k)],
            checks=checks, reruns=reruns, failed_runs=self.failed_runs(workflow_runs, failed_suites),
            statements=self.statements(self.pages(f"{root}/issues/{number}/comments"), reviews),
            changes_requested=self.changes_requested(reviews))

    @staticmethod
    def run_name(workflow_run):
        """GitHub allows a run without a name."""
        return workflow_run.get("name") or workflow_run.get("path") or "unnamed"

    def unfinished(self, workflow_runs):
        """`name (status)` of each run that has not ended, once each."""
        return list(dict.fromkeys(f"{self.run_name(r)} ({r['status']})"
                                  for r in workflow_runs if r["status"] != "completed"))

    def failed_runs(self, workflow_runs, failed_suites):
        """`name (ending)` of the last run of each workflow and event, once each, when it ended in anything but success
        and is not in `failed_suites`. A skipped run doesn't count as the last one: it can't hide a bad ending."""
        last = {}
        for r in workflow_runs:
            origin = r["workflow_id"], r["event"]
            if r["status"] == "completed" and r.get("conclusion") in ("skipped", "neutral"):
                continue
            if origin not in last or r["check_suite_id"] > last[origin]["check_suite_id"]:
                last[origin] = r
        return list(dict.fromkeys(f"{self.run_name(r)} ({r.get('conclusion') or 'no conclusion'})"
                                  for r in last.values()
                                  if r["status"] == "completed" and r.get("conclusion") != "success"
                                  and r["check_suite_id"] not in failed_suites))

    def checks(self, root, head, workflow_runs):
        """Worst state of each name, the reruns that may replace a failed one, and the suites with a failed check.
        A success counts only from the newest run of its workflow and event. Any other result stays until the same
        check succeeds or fails again there: a skip or a rerun that is still going can't hide a failure."""
        source = {r["check_suite_id"]: (r["workflow_id"], r["event"]) for r in workflow_runs}
        runs = self.pages(f"{root}/commits/{head}/check-runs?filter=latest", "check_runs")
        results = []
        for run in runs:
            suite = run["check_suite"]["id"]
            state = self.CHECK_STATES.get(run["conclusion"], "failed") if run["status"] == "completed" else "pending"
            results.append(((source.get(suite, suite), run["name"]), suite, state))
        newest, last_finished = {}, {}
        for suite, origin in [*source.items(), *((suite, key[0]) for key, suite, _ in results)]:
            newest[origin] = max(suite, newest.get(origin, suite))
        for key, suite, state in results:
            if state in ("success", "failed"):
                last_finished[key] = max(suite, last_finished.get(key, suite))
        finished = {(key, suite) for key, suite, state in results if state != "pending"}

        def rerun(key, suite):   # only for the refusal's text
            return self.unfinished([r for r in workflow_runs if source[r["check_suite_id"]] == key[0]
                                    and r["check_suite_id"] > suite and (key, r["check_suite_id"]) not in finished])

        found = [(key[1], state, rerun(key, suite) if state == "failed" else [])
                 for key, suite, state in results if suite >= last_finished.get(key, suite)
                 and (state != "success" or suite == newest[key[0]])]
        found += [(s["context"], {"success": "success", "pending": "pending"}.get(s["state"], "failed"), [])
                  for s in self.pages(f"{root}/commits/{head}/status", "statuses")]
        states, reruns = {}, {}
        for name, state, again in found:
            states[name] = max(state, states.get(name, state), key=self.WORST_LAST.index)
            if state == "failed":
                reruns.setdefault(name, []).append(again)
        # When one of the failures behind a name has no rerun, waiting won't clear it, so none is reported.
        reruns = {name: list(dict.fromkeys(sum(runs, []))) for name, runs in reruns.items() if all(runs)}
        return states, reruns, {suite for _, suite, state in results if state == "failed"}

    def statements(self, comments, reviews):
        found = [(c["created_at"], Statement(self.login(c), c["body"] or "", "", c["updated_at"] != c["created_at"]))
                 for c in comments]
        found += [(r["submitted_at"], Statement(
                      self.login(r), "" if r["state"] == "DISMISSED" else r["body"] or "", r["commit_id"] or ""))
                  for r in reviews if r["state"] != "PENDING"]
        return [statement for _, statement in sorted(found, key=lambda f: f[0])]

    @staticmethod
    def login(item):
        return item["user"]["login"] if item["user"] else "ghost"   # GitHub's name for a deleted account

    def changes_requested(self, reviews):
        asking = set()
        for r in reviews:   # oldest first; a comment or a dismissed review changes nothing
            if r["state"] == "CHANGES_REQUESTED":
                asking.add(self.login(r))
            elif r["state"] == "APPROVED":
                asking.discard(self.login(r))
        return sorted(asking)

    def unresolved_threads(self, repo, number):
        owner, name = repo.split("/")
        pages = self.api("graphql", "--paginate", "--slurp", "-f", f"query={self.THREADS}", "-f", f"owner={owner}",
                         "-f", f"name={name}", "-F", f"number={number}")
        return sum(not t["isResolved"] for page in pages
                   for t in page["data"]["repository"]["pullRequest"]["reviewThreads"]["nodes"])

    def merge(self, repo, number, sha, title, message):
        """Squash-merge. GitHub refuses with 409 when the head is no longer `sha`."""
        path = f"repos/{repo}/pulls/{number}"
        try:
            res = self.api("-X", "PUT", f"{path}/merge", "-f", f"sha={sha}", "-f", "merge_method=squash",
                           "-f", f"commit_title={title}", "-f", f"commit_message={message}")
            if res["merged"] is True:
                return res["sha"]
            error = f"GitHub answered {res}"
        except (Unreadable, KeyError, TypeError, ValueError) as e:
            error = str(e)
        if "(HTTP 4" in error:   # GitHub looked at the request and said no
            raise Unreadable(error)
        # No clear answer: a timeout or a 502 can follow a merge that went through.
        try:
            pr = self.api(path)
            if pr["merged"] is True and pr["head"]["sha"] == sha:
                return pr["merge_commit_sha"]
        except (Unreadable, KeyError, TypeError, ValueError):
            pass
        raise OutcomeUnknown(f"the merge call gave no clear answer ({error}); it may still have merged")


SERVICES = {"github": GitHub}


def load_settings(path, repo):
    try:
        with open(path) as f:
            settings = json.load(f)[repo]
    except KeyError:
        raise Unreadable(f"{repo} has no entry in {path}")
    except (OSError, ValueError) as e:
        raise Unreadable(f"can't read the settings: {e}")

    def text(value):
        return isinstance(value, str) and value.strip() != ""

    def texts(value):
        return isinstance(value, list) and all(text(v) for v in value)

    def path_entry(value):   # refuse common spellings that would match nothing; it can't catch a wrong name
        dead = r"//|(^|/)\.\.?(/|$)|[?\[\]!\\]|\*.*/.|/.*\*|^\s|\s$|\s#|\s\S*@"   # the last two: a comment, an owner
        return not re.search(dead, value) and value.strip("/") != ""

    try:
        problems = [name for name, ok in (
            ("service", settings["service"] in SERVICES),
            ("base", text(settings["base"])),
            ("authors", texts(settings["authors"])),
            ("checks", texts(settings["checks"]) and settings["checks"] != []),
            ("reviewer", text(settings["reviewer"]["login"]) and text(settings["reviewer"]["clean"])),
            ("human_only", texts(settings["human_only"]) and all(map(path_entry, settings["human_only"]))))
            if not ok]
    except (KeyError, TypeError) as e:
        raise Unreadable(f"the settings for {repo} are incomplete: {e}")
    if problems:
        raise Unreadable(f"the settings for {repo} have a bad value for {', '.join(problems)}")
    return settings


def run(repo, number, sha, settings_path, services=SERVICES):
    """(merged commit, []) or (None, reasons)."""
    try:
        settings = load_settings(settings_path, repo)
        service = services[settings["service"]]()
        pr = service.read(repo, number)
        reasons = refusals(pr, settings, sha)
        if reasons:
            return None, reasons
        return service.merge(repo, number, sha, f"{pr.title} (#{number})", summary_paragraph(pr.body)), []
    except Unreadable as e:
        return None, [str(e)]
    except (KeyError, TypeError, ValueError, IndexError, AttributeError) as e:   # an answer in a shape we don't know
        return None, [f"unexpected answer from the git service ({type(e).__name__}: {e})"]


def one_line(text):
    """No control characters: a file name with a line break must not print a line of its own."""
    return "".join(c if c.isprintable() else "?" for c in text)


def main(argv):
    if (len(argv) != 3 or not re.fullmatch(r"[\w.-]+/[\w.-]+", argv[0]) or not re.fullmatch(r"[1-9]\d*", argv[1])
            or not re.fullmatch(r"[0-9a-f]{40}", argv[2])):
        print("usage: merge-pr <owner/repo> <number> <full 40-character head sha>", file=sys.stderr)
        return EXIT_USAGE
    try:
        merged, reasons = run(argv[0], int(argv[1]), argv[2], os.path.expanduser(SETTINGS))
    except OutcomeUnknown as e:
        print(one_line(f"unknown: {e}"), file=sys.stderr)
        return EXIT_UNKNOWN
    for reason in reasons:
        print(one_line(f"refused: {reason}"), file=sys.stderr)
    if merged is None:
        return EXIT_REFUSED
    print(f"merged {merged}")
    return EXIT_MERGED


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
