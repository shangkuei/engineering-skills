# AGENTS.md

Guidance for coding agents working in this repository. For what the pack is and how to install it, see [README.md](README.md).

## Layout

| Path | Contents |
| --- | --- |
| `skills/<name>/SKILL.md` | One skill per folder. The folder name matches the `name` in the frontmatter. |
| `skills/<name>/references/` | Supporting files the skill loads on demand. `references/shared/` holds copies of files that several skills use. |
| `skills/<name>/agents/openai.yaml` | Present on entry skills only. It sets `allow_implicit_invocation: false` for Codex. |
| `agents/*.md` | Specialist reviewer agents that the entry skills call. |
| `docs/upstreams.md` | Provenance log for every ported skill: source, pinned commit, license, and what was adopted. |
| `docs/licenses/` | License texts of upstream sources other than the baseline, which is in `LICENSE`. |
| `evals/routing/` | Routing eval: which skill `claude -p` picks first for each prompt. `routing_diff.py` compares two revisions for the skills whose trigger changed. |
| `.githooks/pre-push` | Git hook that runs `routing_diff.py` on every commit a push sends. Enable with `git config core.hooksPath .githooks`. |
| `scripts/routing_eval_hook.py` | Claude Code `PreToolUse` hook, set in `.claude/settings.json`, that stops an agent pushing with the pre-push hook disabled or skipped. |
| `scripts/check-shared-refs.sh` | Fails when the copies of a shared reference differ. |

## Editing skills

- **Entry skills** (`spec`, `plan`, `build`, `test`, `review`, `constraints`, `ship`) set `disable-model-invocation: true` and have an `agents/openai.yaml`, so they only run when invoked by name. Keep both in step when you add or rename one.
- **Descriptions decide routing.** Start with what the skill does, then list concrete "Use when ..." triggers. Add "Not for ... (use X)" when a neighbouring skill could be picked instead. Edits to installed skills take effect immediately through the symlinks, so run `evals/routing/routing_diff.py` before you push a description change and record the result in `evals/routing/README.md`. The `.githooks/pre-push` hook runs the same comparison on every push and blocks it when routing regresses or a changed skill has no eval prompts; enable it once with `git config core.hooksPath .githooks`.
- **The routing gate catches a forgotten eval; it is not a security boundary.** Anyone can skip a git hook. `scripts/routing_eval_hook.py` blocks whole classes of skipping (`--no-verify` and its abbreviations, any `hookspath` override, `--config-env`, `GIT_CONFIG_*`), matched case-insensitively. A new spelling of one of those classes is a bug to fix there. A bypass that takes deliberate effort, such as editing the hook or pushing through another tool, is out of scope.
- **Keep each skill self-contained.** A skill must work when it is installed alone, which is why shared references are copied, not linked. If you change a file under `references/shared/`, update every copy and run `scripts/check-shared-refs.sh`.
- When you add a skill, also add it to the routing map in `skills/using-agent-skills/SKILL.md` and to the tables in `README.md`.

## Porting from upstream

Use the `skill-port` skill. Every port must:

1. Pin the source commit and record the source, destination, and behavior adopted in `docs/upstreams.md`.
2. Keep the upstream license and notices. Add the license text to `docs/licenses/` if it is not already there. For Apache-2.0 sources, also carry over any NOTICE content and state that the files were modified.
3. Adopt the behavior in this pack's own wording, not by copying text wholesale. Do not port from a source without a license that permits it.

## Checks

```bash
scripts/check-shared-refs.sh
```

```bash
python3 evals/routing/route_eval.py evals/routing/stress-test-trio.json results.json 2 <model-id>
```

```bash
python3 evals/routing/routing_diff.py
```

Run `route_eval.py` from a directory that has no project `.claude/`, so only the installed skills compete. `routing_diff.py` builds its own scratch directories, so it runs from the repo root. Both call the Claude API.

## Git

Use conventional commits (`feat:`, `fix:`, `docs:`, `chore:`, ...). Keep a port, a trigger change, and an unrelated edit in separate commits.
