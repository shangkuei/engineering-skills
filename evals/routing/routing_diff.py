"""Before-and-after routing eval for skills whose trigger changed between two revisions.

Finds skills whose SKILL.md frontmatter differs between BASE and HEAD, runs every
eval set under evals/routing/ that names one of them against each revision's
skills, and writes a Markdown report. Each revision's skills are copied into a
scratch `.claude/skills/` and run with `--setting-sources project`, so the
skills installed in ~/.claude/skills never compete.

Exit status: 0 when nothing regressed, 1 when a set lost more than the
tolerance or a changed skill has no eval prompts, 2 when git or an eval run
failed (an auth or API error must not pass as a clean comparison).
"""
import argparse, glob, io, json, os, shutil, subprocess, sys, tarfile, tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import route_eval

WORKTREE = "WORKTREE"
SETS_DIR = "evals/routing"
SETS_GLOB = SETS_DIR + "/*.json"
# Two runs of the same descriptions can differ by a hit, so a one-hit drop is not a regression.
DEFAULT_TOLERANCE = 1

def git(*args):
    return subprocess.run(["git", *args], check=True, capture_output=True, text=True).stdout

def frontmatter(text):
    """The YAML block between the first two `---` lines; descriptions and invocation flags live here."""
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        return ""
    for i, line in enumerate(lines[1:], 1):
        if line.strip() == "---":
            return "\n".join(lines[1:i])
    return ""

def skill_frontmatters(rev):
    """Map skill name -> frontmatter for a git revision, or for the working tree when rev is WORKTREE."""
    if rev == WORKTREE:
        paths = glob.glob("skills/*/SKILL.md")
        read = lambda p: open(p).read()
    else:
        paths = [p for p in git("ls-tree", "-r", "--name-only", rev, "skills").splitlines()
                 if p.count("/") == 2 and p.endswith("/SKILL.md")]
        read = lambda p: git("show", f"{rev}:{p}")
    return {p.split("/")[1]: frontmatter(read(p)) for p in paths}

def model_invocable(fm):
    return "disable-model-invocation: true" not in fm

def changed_skills(base, head):
    """Skills added, removed, or with edited frontmatter, plus whether head lets the model pick them."""
    b, h = skill_frontmatters(base), skill_frontmatters(head)
    return {name: model_invocable(h.get(name, "")) and name in h
            for name in sorted(set(b) | set(h)) if b.get(name) != h.get(name)}

def materialize(rev, dest):
    """Copy a revision's skills/ into dest/.claude/skills and return dest."""
    target = os.path.join(dest, ".claude", "skills")
    if rev == WORKTREE:
        shutil.copytree("skills", target, symlinks=True)
        return dest
    os.makedirs(os.path.dirname(target))
    data = subprocess.run(["git", "archive", rev, "skills"], check=True, capture_output=True).stdout
    with tarfile.open(fileobj=io.BytesIO(data)) as tar:
        tar.extractall(os.path.dirname(target), filter="data")
    return dest

def load_sets(rev):
    """Eval sets as committed at rev, or on disk for WORKTREE, so uncommitted cases cannot change a commit's result."""
    if rev == WORKTREE:
        sets = {}
        for p in sorted(glob.glob(SETS_GLOB)):
            with open(p) as f:
                sets[p] = json.load(f)
        return sets
    paths = [p for p in git("ls-tree", "--name-only", rev, SETS_DIR + "/").splitlines() if p.endswith(".json")]
    return {p: json.loads(git("show", f"{rev}:{p}")) for p in sorted(paths)}

def select_sets(sets, skills):
    """Eval sets about at least one of the given skills, as a positive or a `not:` case."""
    return {p: items for p, items in sets.items() if skills & route_eval.competitors(items)}

def compare(base_out, head_out):
    """Rows whose hit count moved, as (query, expect, base got, head got, delta)."""
    return [(b["query"], b["expect"], b["got"], h["got"], h["hits"] - b["hits"])
            for b, h in zip(base_out, head_out) if b["hits"] != h["hits"]]

def failed_runs(outs):
    """Runs that never reached routing (auth, API or timeout), as (query, result)."""
    return [(o["query"], g) for o in outs for g in o["got"] if g == "timeout" or g.startswith("error:")]

def report(base, head, changed, uncovered, results, runs, model, tolerance):
    lines = ["## Routing eval: before and after", "",
             f"Base `{base}` vs head `{head}`, model `{model}`, {runs} run(s) per prompt.", "",
             "Changed triggers: " + ", ".join(f"`{s}`" for s in changed) + ".", ""]
    if uncovered:
        lines += ["**No eval prompts expect** " + ", ".join(f"`{s}`" for s in uncovered)
                  + ". Add cases to a set under `evals/routing/` so the trigger is tested.", ""]
    if results:
        lines += ["| Eval set | Base | Head | Change |", "| --- | --- | --- | --- |"]
        for path, (b, h, n) in results.items():
            flag = " (regression)" if b - h > tolerance else ""
            lines.append(f"| `{os.path.basename(path)}` | {b}/{n} | {h}/{n} | {h - b:+d}{flag} |")
        lines.append("")
    return lines

def resolve_base(base, head):
    """Compare against the merge base, so commits that landed on base after the branch point do not count."""
    return git("merge-base", base, "HEAD" if head == WORKTREE else head).strip()

def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--base", default="origin/main", help="base revision (default: origin/main)")
    ap.add_argument("--head", default=WORKTREE, help=f"head revision, or {WORKTREE} for uncommitted files (default)")
    ap.add_argument("--model", default="sonnet")
    ap.add_argument("--runs", type=int, default=2)
    ap.add_argument("--tolerance", type=int, default=DEFAULT_TOLERANCE, help="hits a set may lose before it fails")
    ap.add_argument("--report", help="also write the Markdown report to this file")
    args = ap.parse_args(argv)

    try:
        base = resolve_base(args.base, args.head)
        changed = changed_skills(base, args.head)
    except subprocess.CalledProcessError as e:
        print(f"git failed: {' '.join(e.cmd)}\n{e.stderr}", file=sys.stderr)
        return 2

    routable = {s for s, invocable in changed.items() if invocable}
    if not routable:
        print("No model-invocable skill trigger changed; nothing to evaluate.")
        return 0

    try:
        sets = select_sets(load_sets(args.head), routable)
    except subprocess.CalledProcessError as e:
        print(f"git failed: {' '.join(e.cmd)}\n{e.stderr}", file=sys.stderr)
        return 2
    # Only a positive case tests that the trigger fires; `not:` cases alone leave it untested.
    covered = {it["expect"] for items in sets.values() for it in items}
    uncovered = sorted(routable - covered)

    if sets and shutil.which("claude") is None:
        print("The routing eval needs the `claude` CLI, signed in, with network access to the Claude API, "
              "and it is not on PATH here. This environment cannot check the trigger change "
              f"({', '.join(sorted(routable))}); push it from a machine that can run the eval.", file=sys.stderr)
        return 2

    results, details, failures = {}, [], []
    with tempfile.TemporaryDirectory(prefix="routing-diff-") as tmp:
        base_dir = materialize(base, os.path.join(tmp, "base"))
        head_dir = materialize(args.head, os.path.join(tmp, "head"))
        for path, items in sets.items():
            print(f"Running {path} on base and head ...", file=sys.stderr)
            b = route_eval.run(items, args.runs, args.model, base_dir)
            h = route_eval.run(items, args.runs, args.model, head_dir)
            failures += failed_runs(b) + failed_runs(h)
            n = len(items) * args.runs
            results[path] = (sum(o["hits"] for o in b), sum(o["hits"] for o in h), n)
            for q, exp, bg, hg, d in compare(b, h):
                details.append(f"| {d:+d} | `{exp}` | {', '.join(bg)} | {', '.join(hg)} | {q[:80]} |")

    if failures:
        print(f"{len(failures)} eval run(s) failed before routing, so the comparison is not valid:", file=sys.stderr)
        for q, g in failures[:5]:
            print(f"  {g[:120]}  ({q[:50]})", file=sys.stderr)
        return 2

    lines = report(args.base, args.head, sorted(routable), uncovered, results, args.runs, args.model, args.tolerance)
    if details:
        lines += ["<details><summary>Prompts whose routing changed</summary>", "",
                  "| Change | Expect | Base got | Head got | Prompt |", "| --- | --- | --- | --- | --- |",
                  *details, "", "</details>", ""]
    text = "\n".join(lines)
    print(text)
    if args.report:
        with open(args.report, "w") as f:
            f.write(text)

    regressed = any(b - h > args.tolerance for b, h, _ in results.values())
    return 1 if regressed or uncovered else 0

if __name__ == "__main__":
    sys.exit(main())
