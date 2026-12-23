#!/usr/bin/env python3
"""Merge one pull request, only when every merge rule holds on the exact commit named.

    merge-pr <owner/repo> <number> <head-sha>

Prints `merged <sha>` and exits 0 only when the pull request was merged. Otherwise prints one
`refused:` line per broken rule and exits 1. A rule that can't be read counts as broken.

Install a copy outside every checkout, with its settings in ~/.config/merge-pr.json, and keep both
unwritable by agents: whoever can edit them can change the rules. The settings hold one entry per
repository, and a repository without an entry is refused:

    {"acme/billing": {
        "service": "github",
        "base": "main",
        "checks": ["test"],
        "reviewer": {"login": "chatgpt-codex-connector[bot]", "clean": "Didn't find any major issues"},
        "human_only": ["AGENTS.md", ".github/"]}}

`human_only` holds exact paths, or folders ending in `/`. The reviewer must post from an account the
agent doesn't use, and name the commit it reviewed.

The rules below know nothing about a git service. Everything service-specific is in one class with
read() and merge(), listed in SERVICES.

It is a guard against habit, not a security boundary: an agent's own login may be able to merge too.
"""
import json, os, re, subprocess, sys
from dataclasses import dataclass, field
from urllib.parse import quote

SETTINGS = "~/.config/merge-pr.json"
TIMEOUT_SECONDS = 60
MIN_SHA_PREFIX = 10   # Codex shortens the reviewed commit to 10 characters
BLOCKED_TITLE = re.compile(r"\bWIP\b|\bDO NOT MERGE\b|^\s*\[?DRAFT\b[\]:]", re.I)


class Unreadable(Exception):
    """Something a rule needs could not be read, so the pull request can't be merged."""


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
    unresolved_threads: int
    files: list = field(default_factory=list)              # every changed path, plus a renamed file's old path
    checks: dict = field(default_factory=dict)             # name -> "success", "pending", "failed" or "skipped"
    statements: list = field(default_factory=list)         # (login, text, commit or None), oldest first
    changes_requested: list = field(default_factory=list)  # logins whose latest review requests changes


# Rules. Each yields a reason to refuse, and yields nothing when it holds.

def state_rule(pr, settings, sha):
    if not pr.is_open:
        yield "the pull request is not open"
    if pr.draft:
        yield "the pull request is a draft"
    if BLOCKED_TITLE.search(pr.title):
        yield f"the title marks it as not ready: {pr.title}"
    if pr.base != settings["base"]:
        yield f"it targets {pr.base}, not {settings['base']}"


def head_rule(pr, settings, sha):
    if pr.head != sha:
        yield f"the head is now {pr.head}, not {sha}; check the new commits first"
    if not pr.contains_base_tip:
        yield f"the branch is behind {pr.base}; rebase it"


def checks_rule(pr, settings, sha):
    for name in settings["checks"]:
        state = pr.checks.get(name, "missing")
        if state != "success":
            yield f"required check {name} is {state}"
    for name, state in sorted(pr.checks.items()):
        if state == "failed" and name not in settings["checks"]:
            yield f"check {name} failed"


def names_commit(text, commit, sha):
    if commit:
        return commit == sha
    return any(sha.startswith(word) for word in re.findall(rf"\b[0-9a-f]{{{MIN_SHA_PREFIX},40}}\b", text))


def review_rule(pr, settings, sha):
    login, clean = settings["reviewer"]["login"], settings["reviewer"]["clean"]
    if login == pr.author:
        yield f"the reviewer {login} also opened the pull request"
    about_head = [text for who, text, commit in pr.statements if who == login and names_commit(text, commit, sha)]
    if not about_head:
        yield f"{login} has not reviewed {sha}"
    elif clean not in about_head[-1]:   # the latest word counts, so findings after a clean review block
        yield f"the latest review by {login} on this commit is not clean"
    for who in pr.changes_requested:
        yield f"{who} requested changes"
    if pr.unresolved_threads:
        yield f"{pr.unresolved_threads} unresolved review thread(s)"


def human_only_rule(pr, settings, sha):
    for path in sorted(set(pr.files)):
        if any(path.startswith(p) if p.endswith("/") else path == p for p in settings["human_only"]):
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
    THREADS = """query($owner: String!, $name: String!, $number: Int!, $endCursor: String) {
      repository(owner: $owner, name: $name) { pullRequest(number: $number) {
        reviewThreads(first: 100, after: $endCursor) {
          nodes { isResolved } pageInfo { hasNextPage endCursor } } } } }"""

    def api(self, *args):
        cmd = ["gh", "api", "--hostname", "github.com", *args]
        try:
            res = subprocess.run(cmd, capture_output=True, text=True, timeout=TIMEOUT_SECONDS)
        except (OSError, subprocess.TimeoutExpired) as e:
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
        return PullRequest(
            is_open=pr["state"] == "open", draft=pr["draft"], title=pr["title"], body=pr["body"] or "",
            author=pr["user"]["login"], base=base, head=head,
            contains_base_tip=self.api(f"{root}/compare/{quote(base, safe='')}...{head}")["behind_by"] == 0,
            unresolved_threads=self.unresolved_threads(repo, number),
            files=[f[k] for f in files for k in ("filename", "previous_filename") if f.get(k)],
            checks=self.checks(root, head),
            statements=self.statements(self.pages(f"{root}/issues/{number}/comments"), reviews),
            changes_requested=self.changes_requested(reviews))

    def checks(self, root, head):
        states = {}
        # Oldest first, so the newest run of a name wins: a superseded run stays listed as cancelled.
        for run in sorted(self.pages(f"{root}/commits/{head}/check-runs?filter=latest", "check_runs"),
                          key=lambda r: r["id"]):
            done = run["status"] == "completed"
            states[run["name"]] = self.CHECK_STATES.get(run["conclusion"], "failed") if done else "pending"
        for status in self.pages(f"{root}/commits/{head}/status", "statuses"):
            state = {"success": "success", "pending": "pending"}.get(status["state"], "failed")
            if states.get(status["context"], "success") == "success":   # a status can't turn a check run green
                states[status["context"]] = state
        return states

    def statements(self, comments, reviews):
        found = [(c["created_at"], c["user"], c["body"], None) for c in comments]
        found += [(r["submitted_at"], r["user"], r["body"], r["commit_id"]) for r in reviews if r.get("submitted_at")]
        found.sort(key=lambda s: s[0])
        return [(user["login"], body or "", commit) for _, user, body, commit in found if user]

    def changes_requested(self, reviews):
        latest = {}
        for r in reviews:   # GitHub lists them oldest first; a plain comment doesn't lift a request for changes
            if r["user"] and r["state"] in ("APPROVED", "CHANGES_REQUESTED", "DISMISSED"):
                latest[r["user"]["login"]] = r["state"]
        return sorted(who for who, state in latest.items() if state == "CHANGES_REQUESTED")

    def unresolved_threads(self, repo, number):
        owner, name = repo.split("/")
        pages = self.api("graphql", "--paginate", "--slurp", "-f", f"query={self.THREADS}", "-f", f"owner={owner}",
                         "-f", f"name={name}", "-F", f"number={number}")
        return sum(not t["isResolved"] for page in pages
                   for t in page["data"]["repository"]["pullRequest"]["reviewThreads"]["nodes"])

    def merge(self, repo, number, sha, title, message):
        """Squash-merge. GitHub refuses with 409 when the head is no longer `sha`."""
        res = self.api("-X", "PUT", f"repos/{repo}/pulls/{number}/merge", "-f", f"sha={sha}",
                       "-f", "merge_method=squash", "-f", f"commit_title={title}", "-f", f"commit_message={message}")
        if res.get("merged") is not True:
            raise Unreadable(f"GitHub did not confirm the merge: {res.get('message')}")
        return res["sha"]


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

    try:
        problems = [name for name, ok in (
            ("service", settings["service"] in SERVICES),
            ("base", text(settings["base"])),
            ("checks", texts(settings["checks"]) and settings["checks"] != []),
            ("reviewer", text(settings["reviewer"]["login"]) and text(settings["reviewer"]["clean"])),
            ("human_only", texts(settings["human_only"]))) if not ok]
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


def main(argv):
    if (len(argv) != 3 or not re.fullmatch(r"[\w.-]+/[\w.-]+", argv[0]) or not re.fullmatch(r"[1-9]\d*", argv[1])
            or not re.fullmatch(r"[0-9a-f]{40}", argv[2])):
        print("usage: merge-pr <owner/repo> <number> <full 40-character head sha>", file=sys.stderr)
        return 2
    merged, reasons = run(argv[0], int(argv[1]), argv[2], os.path.expanduser(SETTINGS))
    for reason in reasons:
        print(f"refused: {reason}", file=sys.stderr)
    if merged is None:
        return 1
    print(f"merged {merged}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
