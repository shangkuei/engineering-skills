# Routing evals

Checks which skill `claude -p` invokes first for each prompt, using the skills installed in `~/.claude/skills`. Run from a directory with no project `.claude/` so only the installed skills compete.

```bash
python3 evals/routing/route_eval.py evals/routing/stress-test-trio.json results.json 2 <model-id>
```

`expect: "other"` means the prompt must not route to idea-refine, interview-me, or doubt-driven-development.

| Date | Descriptions | Result |
| --- | --- | --- |
| 2026-12-09 | Before the trigger cleanup | 24/34 |
| 2026-12-09 | After the trigger cleanup | 32/34 |

The remaining miss is the vague "build me a dashboard" prompt, which the host's own Artifact tool picks up before any skill.
