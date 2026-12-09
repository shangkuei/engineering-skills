"""Routing eval: which skill does `claude -p` invoke first for each query?"""
import json, os, re, subprocess, sys, time, select
from concurrent.futures import ThreadPoolExecutor

TIMEOUT = 90
SKILL_PATH = re.compile(r"/skills/([a-z0-9-]+)/SKILL\.md")

def first_skill(query, model, extra):
    cmd = ["claude", "-p", query, "--output-format", "stream-json", "--verbose", "--model", model, *extra]
    env = {k: v for k, v in os.environ.items() if k != "CLAUDECODE"}
    p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, cwd=os.getcwd(), env=env, text=True)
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

def hit(expect, got):
    if got.startswith(("error", "timeout")):
        return False
    if expect.startswith("not:"):
        return got != expect[4:]
    if expect == "other":
        return got not in TRIO
    return got == expect

def main(eval_path, out_path, runs, model, extra=()):
    items = json.load(open(eval_path))
    jobs = [(i, r) for i in range(len(items)) for r in range(runs)]
    with ThreadPoolExecutor(6) as ex:
        res = list(ex.map(lambda j: (j, first_skill(items[j[0]]["query"], model, extra)), jobs))
    out = []
    for i, it in enumerate(items):
        got = [s for (j, s) in res if j[0] == i]
        out.append({**it, "got": got, "hits": sum(hit(it["expect"], g) for g in got)})
    json.dump(out, open(out_path, "w"), indent=2)
    total = sum(o["hits"] for o in out); n = len(items) * runs
    print(f"{total}/{n} routed as expected")
    for o in out:
        print(f"  {o['hits']}/{runs} expect={o['expect']:<26} got={o['got']}  {o['query'][:60]}")

TRIO = {"idea-refine", "interview-me", "doubt-driven-development"}
if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2], int(sys.argv[3]), sys.argv[4], sys.argv[5:])
