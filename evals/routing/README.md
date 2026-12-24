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

## Before-and-after check for trigger changes

`routing_diff.py` does the before-and-after comparison for you. It finds every skill whose `SKILL.md` frontmatter changed between two revisions, runs each eval set here that expects one of those skills against both revisions' skills, and prints a Markdown report. Each revision's skills are copied into a scratch `.claude/skills/` and run with `--setting-sources project`, so the skills installed in `~/.claude/skills` never compete.

```bash
python3 evals/routing/routing_diff.py                      # origin/main vs your uncommitted files
python3 evals/routing/routing_diff.py --base 0ca5823 --head HEAD --runs 1
```

It exits 1 when a set loses more than one hit (two runs of the same descriptions can differ by one), or when a changed skill has no prompts in any set. In that case, add cases that expect the skill to an existing set or a new `*.json` here. Entry skills with `disable-model-invocation: true` are skipped, since only their name invokes them.

`.githooks/pre-push` runs this on every push. Git hands the hook the exact commits being pushed, so it checks each one against `origin/main` however the push was written (branches, `--tags`, `--repo`, a commit and push in one command), and reads the eval sets from that commit, so an uncommitted eval file cannot make it pass. It blocks the push with the report when the check fails or an eval run errors. Pushes with no trigger change pass without calling the API. Enable it once per clone:

```bash
git config core.hooksPath .githooks
```

For agents, `scripts/agent_guard.py` (wired for Claude Code, Codex, and Antigravity) blocks a commit or push in a clone where `core.hooksPath` is unset, such as a new remote environment, and names the command that turns the hooks on. It also blocks `--no-verify`, `commit -n`, or a `core.hooksPath` override, and a commit or push when `core.hooksPath` points somewhere else.

The eval needs the `claude` CLI, signed in, with network access to the Claude API. Where it is missing, a push that changes a trigger is blocked with a message saying so; push that change from a machine that can run the eval. Pushes without a trigger change are unaffected. Set `ROUTING_EVAL_MODEL` to change the model from `sonnet`.

Unit tests for the deterministic parts and for the hooks: `python3 -m unittest discover -s evals/routing -v`.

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

## pr-review-and-merge-policy.json

Checks the trigger of the new `pr-review-and-merge-policy` skill. The first four prompts should route to it; the last four are neighbours that must not (`prepare-pr`, `code-review-and-quality`, `git-workflow-and-versioning`, `constraint-driven-development`).

| Date | Descriptions | Result |
| --- | --- | --- |
| 2026-12-10 | `routing_diff.py`, `origin/main` vs PR head `1c814ba`, 2 runs, Sonnet | Base 8/16, head 13/16 (+5, no regressions). |
| 2026-12-10 | Same head, skills alone, 2 runs, Sonnet | 16/16. All four neighbour prompts went to their own skills (`prepare-pr`, `code-review-and-quality`, `git-workflow-and-versioning`, `constraint-driven-development`). |

The "merge without me when the review is clean" and "define a review process" prompts hit on one pass and missed on the other, so they are the unstable ones.

## enforce-rules-with-hooks.json

Checks the trigger of the new `enforce-rules-with-hooks` skill. The first four prompts should route to it; the last four are neighbours that must not (a code-content correction for `constraint-driven-development`, a PR policy, a `CLAUDE.md` edit, and a CI workflow).

| Date | Descriptions | Result |
| --- | --- | --- |
| 2026-12-11 | `routing_diff.py`, base `55febfe` vs head `267e6ed`, 2 runs, Sonnet | Base 8/16, head 16/16 (+8, no regressions). All four positive prompts went from `Bash` with no skill to `enforce-rules-with-hooks` on both runs. |

`repeated-correction.json` on the same two revisions, 2 runs, Sonnet: base 10/12, head 12/12. No prompt routed to `enforce-rules-with-hooks`; the "stop using `any`" prompt went to `constraint-driven-development` on both head runs (base: `Bash` twice).

## setup-auto-merge.json

Checks the trigger of the new `setup-auto-merge` skill. The first four prompts should route to it; the last four are neighbours that must not (a merge policy, a `--no-verify` hook, a diff review, and a CI workflow). The `pr-review-and-merge-policy` and `enforce-rules-with-hooks` sets each gained one `not:setup-auto-merge` prompt, so they run whenever this trigger changes.

| Date | Descriptions | Result |
| --- | --- | --- |
| 2026-12-23 | `routing_diff.py`, base `ae2537e` vs the working tree that added the skill, 2 runs, Sonnet | Base 8/16, head 16/16 (+8). `pr-review-and-merge-policy.json` 16/18 on both, `enforce-rules-with-hooks.json` 18/18 on both. |
