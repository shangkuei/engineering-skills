"""Routing eval: which skill does `claude -p` invoke first for each query?"""
import json, os, re, subprocess, sys, time
from concurrent.futures import ThreadPoolExecutor

TIMEOUT = 90
WORKERS = 6
SKILL_PATH = re.compile(r"/skills/([a-z0-9-]+)/SKILL\.md")

def first_skill(query, model, extra=(), cwd=None):
    """Return the skill the first tool call reaches. With cwd, only that directory's .claude/skills compete."""
    cmd = ["claude", "-p", query, "--output-format", "stream-json", "--verbose", "--model", model, *extra]
    if cwd:
        # Drop user-level skills and MCP servers so only the revision under test competes.
        cmd += ["--setting-sources", "project", "--strict-mcp-config", "--no-session-persistence"]
    env = {k: v for k, v in os.environ.items() if k != "CLAUDECODE"}
    p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, cwd=cwd or os.getcwd(), env=env, text=True)
    start = time.time()
    try:
        for line in p.stdout:
            if time.time() - start > TIMEOUT:
                return "timeout"
            try:
                ev = json.loads(line)
            except json.JSONDecodeError:
                continue
            if ev.get("type") == "assistant":
                for c in ev["message"].get("content", []):
                    if c.get("type") != "tool_use":
                        continue
                    name, inp = c.get("name"), c.get("input", {})
                    if name == "Skill":
                        return inp.get("skill", "?")
                    m = SKILL_PATH.search(json.dumps(inp))
                    if name == "Read" and m:
                        return m.group(1)
                    return f"none(tool:{name})"
            if ev.get("type") == "result":
                return "none" if not ev.get("is_error") else f"error:{ev.get('result','')[:80]}"
        err = p.stderr.read()[:200]
        return f"error:{err}"
    finally:
        if p.poll() is None:
            p.kill()

def skill_of(expect):
    """The skill an expectation is about: `not:x` is about x; `other` is about none."""
    return expect[4:] if expect.startswith("not:") else None if expect == "other" else expect

def competitors(items):
    """Skills `other` must avoid: every skill the eval set is about."""
    return {skill_of(it["expect"]) for it in items} - {None}

def is_hit(expect, got, competing):
    """A run that errors or times out never counts. `not:x` passes unless x is picked; `other` unless a competitor is."""
    if got.startswith(("error", "timeout")):
        return False
    if expect.startswith("not:"):
        return got != expect[4:]
    if expect == "other":
        return got not in competing
    return got == expect

def run(items, runs, model, cwd=None, extra=()):
    """Score each item over `runs` runs. Returns the items with `got` and `hits` added."""
    competing = competitors(items)
    jobs = [(i, r) for i in range(len(items)) for r in range(runs)]
    with ThreadPoolExecutor(WORKERS) as ex:
        res = list(ex.map(lambda j: (j, first_skill(items[j[0]]["query"], model, extra, cwd)), jobs))
    out = []
    for i, it in enumerate(items):
        got = [s for (j, s) in res if j[0] == i]
        out.append({**it, "got": got, "hits": sum(is_hit(it["expect"], g, competing) for g in got)})
    return out

def main(eval_path, out_path, runs, model, extra=()):
    with open(eval_path) as f:
        items = json.load(f)
    out = run(items, runs, model, extra=extra)
    with open(out_path, "w") as f:
        json.dump(out, f, indent=2)
    total = sum(o["hits"] for o in out); n = len(items) * runs
    print(f"{total}/{n} routed as expected")
    for o in out:
        print(f"  {o['hits']}/{runs} expect={o['expect']:<26} got={o['got']}  {o['query'][:60]}")

if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2], int(sys.argv[3]), sys.argv[4], sys.argv[5:])
