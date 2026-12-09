# Routing evals

Checks which skill `claude -p` invokes first for each prompt, using the skills installed in `~/.claude/skills`. Run from a directory with no project `.claude/` so only the installed skills compete.

```bash
python3 evals/routing/route_eval.py evals/routing/stress-test-trio.json results.json 2 <model-id>
```

`expect: "other"` means the prompt must not route to idea-refine, interview-me, or doubt-driven-development. `expect: "not:<skill>"` means it must not route to that skill. A run that errors or times out never counts as a hit.

| Date | Descriptions | Result |
| --- | --- | --- |
| 2026-12-09 | Before the trigger cleanup | 24/34 |
| 2026-12-09 | After the trigger cleanup | 32/34 |
| 2026-12-09 | Ponytail port, before (`0ca5823`), 1 run, Sonnet | 15/17 |
| 2026-12-09 | Ponytail port, after, 1 run, Sonnet | 14/17 |

The remaining miss is the vague "build me a dashboard" prompt, which the host's own Artifact tool picks up before any skill.

## Comparing two revisions without touching the installed skills

Make a scratch directory whose `.claude/skills/` holds one symlink per skill of the revision under test (for an old revision, `git archive <rev> skills` into a temporary folder first). Run the eval from that directory and pass `--setting-sources project` after the model id; `route_eval.py` forwards any extra arguments to `claude -p`. That flag drops user-level skills, so only the revision's skills compete.

## review-audit.json

Checks the "audit a whole codebase" trigger added to `code-review-and-quality` in the ponytail port, plus neighbouring audit and review prompts. The eval records the first tool call, and these prompts run in an empty directory, so many first calls are a `Bash` look around. Count only the rows that name a skill.

| Date | Descriptions | Result |
| --- | --- | --- |
| 2026-12-09 | Before the ponytail port (`0ca5823`), 2 runs, Sonnet | 3/16. The two codebase-audit prompts reached no skill (0/4). |
| 2026-12-09 | After the ponytail port, 2 runs, Sonnet | 5/16. The two codebase-audit prompts reached `code-review-and-quality` 3/4. Accessibility held at 2/2. The login-handler security prompt fell from 1/2 to 0/2, with both runs starting in `Bash`. No prompt routed to a wrong skill. |

On the trio set, the one-point drop came from two `doubt-driven-development` prompts that answered without a skill in this single run. The changed descriptions do not touch those skills. Treat the drop as run-to-run noise until a multi-run comparison says otherwise.

## repeated-correction.json

Checks the repeated-correction trigger added to `constraint-driven-development` in the pstack port. Sonnet, 2 runs per prompt. The first four prompts should route to `constraint-driven-development`; the last two must not.

| Date | Descriptions | Repeated-correction prompts | Set-up control | Adjacent controls | Total |
| --- | --- | --- | --- | --- | --- |
| 2026-12-09 | origin/main (5ebe9b0) | 0/6 | 2/2 | 4/4 | 6/12 |
| 2026-12-09 | pstack port, trigger appended to the "Use when" list | 1/6 | 2/2 | 4/4 | 7/12 |
| 2026-12-09 | pstack port, also named in the description's first sentence | 6/6 | 2/2 | 4/4 | 12/12 |

Misses went straight to Bash with no skill. Putting the behavior in the first sentence, not only in the trigger list, is what moved routing.
