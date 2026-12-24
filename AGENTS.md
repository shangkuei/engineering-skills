# AGENTS.md

Guidance for coding agents working in this repository. For what the pack is and how to install it, see [README.md](README.md).

## Layout

| Path | Contents |
| --- | --- |
| `skills/<name>/SKILL.md` | One skill per folder. The folder name matches the `name` in the frontmatter. |
| `skills/<name>/references/` | Supporting files the skill loads on demand. `references/shared/` holds files meant for sharing; when several skills use one, each has an identical copy. |
| `skills/<name>/scripts/` | Present on some skills only. Scripts the skill runs or copies out for use, with their unit tests if they have any. |
| `skills/<name>/agents/openai.yaml` | Present on entry skills only. It sets `allow_implicit_invocation: false` for Codex. |
| `agents/*.md` | Specialist reviewer agents. `launch` calls `code-reviewer`, `security-auditor`, and `test-engineer`; the others are invoked by name. |
| `docs/upstreams.md` | Provenance log for every ported skill: source, pinned commit, license, and what was adopted. |
| `docs/licenses/` | License texts of upstream sources other than the baseline, which is in `LICENSE`. |
| `evals/routing/` | Routing eval: which skill `claude -p` picks first for each prompt. `routing_diff.py` compares two revisions for the skills whose trigger changed. |
| `.githooks/` | Git hooks: `commit-msg`, `pre-commit`, and `pre-push` (see Enforced rules). Enable once per clone with `git config core.hooksPath .githooks`. |
| `scripts/agent_guard.py` | Agent `PreToolUse` hook for shell commands, wired for Claude Code (`.claude/settings.json`), Codex (`.codex/hooks.json`), and Antigravity (`.agents/hooks.json`). Codex runs it only after the maintainer trusts it with `/hooks` in that clone; until then a Codex session has no agent guard. |
| `scripts/check-shared-refs.sh` | Fails when the copies of a shared reference differ. |
| `.github/workflows/checks.yml` | CI: re-runs the shared-reference check, the unit tests, and the commit subject check (PR title included) on every PR and on `main`. |

## Editing skills

- **Entry skills** (`spec`, `plan`, `build`, `test`, `review`, `constraints`, `launch`) set `disable-model-invocation: true` and have an `agents/openai.yaml`, so they only run when invoked by name. Keep both in step when you add or rename one.
- **Descriptions decide routing.** Start with what the skill does, then list concrete "Use when ..." triggers. Add "Not for ... (use X)" when a neighbouring skill could be picked instead. Edits to installed skills take effect immediately through the symlinks, so run `evals/routing/routing_diff.py` before you push a description change and record the result in `evals/routing/README.md`. The pre-push hook checks this (see Enforced rules).
- **The hooks catch habit and forgetting; they are not a security boundary.** Anyone can skip a git hook. `scripts/agent_guard.py` blocks whole classes of skipping (`--no-verify` and its abbreviations, `commit -n`, any `hookspath` override, `--config-env`, `GIT_CONFIG_*`), matched as git parses them, ignoring case. A new spelling of one of those classes, or a legitimate command it blocks, is a bug in the guard (see Enforced rules); its fix comes with a test in `evals/routing/test_hooks.py`. A bypass that takes deliberate effort, such as editing the hook or pushing through another tool, is out of scope.
- **Keep each workflow skill self-contained.** A workflow skill's own instructions and reference files must be usable when it is installed alone, which is why shared references are copied, not linked. It may point to another skill or an agent, including for a later phase. Entry skills, `using-agent-skills`, and `skill-port` are the exceptions: they need other parts of the pack. Entry skills load other skills through `../<skill>/SKILL.md`, `review` also reads the repo-audit reference in `code-review-and-quality`, and `launch` also reads `agents/`, the orchestration guide in `doubt-driven-development`, and the accessibility checklist in `shipping-and-launch`. If you change a file under `references/shared/`, update every copy and run `scripts/check-shared-refs.sh`.
- When you add a skill, also add it to the routing map in `skills/using-agent-skills/SKILL.md` and to the tables in `README.md`.

## Enforced rules

These rules are checked by hooks, by CI (`.github/workflows/checks.yml`), or by both; the Layer column says which. CI can't be skipped from a laptop, but it blocks a merge only while `checks` is a required status check in the main ruleset, which the maintainer sets. Follow the hook's message; don't route around it. If a hook or CI blocks legitimate work, stop and tell the maintainer; the hook's or workflow's fix goes in its own PR, since both are human-only paths.

| Rule | Enforced by | Layer | Effect |
| --- | --- | --- | --- |
| Conventional commit subjects, and a conventional PR title (it becomes the squash commit) | `.githooks/commit-msg`; CI checks the PR's commits and title | Git, CI | Block |
| Copies of a shared reference stay identical | `.githooks/pre-commit`, on the staged files when a commit touches `references/shared/`; CI | Git, CI | Block |
| Unit tests in `evals/routing` pass | `.githooks/pre-push`, on the files of each pushed ref's tip; CI | Git, CI | Block |
| Unit tests for `merge-pr` in `skills/setup-auto-merge/scripts` pass | CI | CI | Block |
| Routing doesn't regress, and a changed trigger has eval prompts | `.githooks/pre-push` | Git | Block |
| Human-only paths need the maintainer | `.githooks/pre-push` prints a note; the approval itself is judgment | Git | Warn |
| Git hooks are enabled (`core.hooksPath=.githooks`) and not skipped | `scripts/agent_guard.py`, on every `git commit` and `git push` | Agent | Block |
| Force-push only as `--force-with-lease=<branch>:<old-head>` | `scripts/agent_guard.py` | Agent | Block |
| Merge only with the pinned call (`sha=<head>`, `merge_method=squash`), never `gh pr merge` | `scripts/agent_guard.py` | Agent | Block |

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
python3 -m unittest discover -s evals/routing -v
```

```bash
python3 -m unittest discover -s skills/setup-auto-merge/scripts -v
```

```bash
python3 evals/routing/route_eval.py evals/routing/stress-test-trio.json results.json 2 <model-id>
```

```bash
python3 evals/routing/routing_diff.py
```

Run `route_eval.py` from a directory that has no project `.claude/`, so only the installed skills compete. `routing_diff.py` builds its own scratch directories, so it runs from the repo root. Both call the Claude API.

## Git

Use conventional commits, with one of these types: `feat`, `fix`, `docs`, `chore`, `refactor`, `test`, `perf`, `build`, `ci`, `style`, `revert`. Keep a port, a trigger change, and an unrelated edit in separate commits.

## Pull requests

These rules apply to every PR, whoever opens it. The default is a review loop: the agent reviews locally, Codex reviews the PR, and the agent merges once the review is clean. The maintainer is asked only when the loop can't settle something, and for the human-only paths below.

### Raising

- Branch from `main` as `<type>/<short-topic>` (agent sessions may use their assigned `claude/...` branch). Keep a port, a trigger change, and an unrelated edit in separate PRs.
- Size counts changed code lines only; skill prose under `skills/`, docs, evals, tests, and generated files don't count.
  - Up to 1,000 code lines by default. Medium, 500 to 1,000, is the usual size for a feature; smaller is fine.
  - Large, 1,000 to 1,500 code lines: only with the maintainer's explicit approval for this PR, asked before it opens. Say in the body that it was approved.
  - Over 1,500: split into sequential PRs.
- Open as a draft. The draft state then tracks the local work, in both directions:
  - **Ready** only once all of the items below hold on the pushed head.
  - **Back to draft** as soon as local work starts again: a review finding to weigh or fix, a bug, a red or pending local check. It stays a draft until the items below hold again on the pushed head.

  Raise checklist:
  - [ ] The local review rounds below have ended with nothing left to fix.
  - [ ] The local checks passed once, after the last round: `scripts/check-shared-refs.sh`, `python3 -m unittest discover -s evals/routing -v`, and `python3 -m unittest discover -s skills/setup-auto-merge/scripts -v`, plus `python3 evals/routing/routing_diff.py` when a skill's frontmatter changed (the `.githooks/pre-push` hook runs it on push).
  - [ ] The body fills every section of `.github/pull_request_template.md`. A PR missing a section is not ready.
  - [ ] When a skill's behavior changed: the `skill-creator` review ran after the last local round and is recorded in the body.
  - [ ] When `AGENTS.md` or `CLAUDE.md` changed: the instruction-file review ran after the last change to either file (a clean rebase doesn't count) and is recorded in the body.
  - [ ] Anything not verified is named in the body, with the reason.
- Never push to a branch you did not open unless its author asked.

### Reviewing

- **Local rounds, before pushing.** Each round, run `/code-review` (or this pack's `review` skill) on `main...HEAD` in a fresh context: give the reviewer the base and head SHAs, the `--stat` file list, and what the change is for, nothing from the authoring session.
- **Weigh every finding** before acting on it: how likely the case is, what happens when it occurs, what the fix costs the skill or script (complexity, risk, new state), and whether it is one instance of a class.
- **Classify every finding** as exactly one of:
  - **Fix**: correct and in scope. Fix it in this round.
  - **Decline**: wrong for this repo, or rare and low impact with a fix that costs more than the failure. Write down the evidence or the weighing.
  - **Defer**: correct but out of scope, including a systematic fix for a whole class. Open a follow-up issue that lists the sites.
  - **Needs human**: a product or design choice, a conflict with something the maintainer decided, or a finding that comes back after it was fixed or declined.
- Stop when a round returns no Fix items. Ask the maintainer, with the open items and their history, on any Needs human item or after 3 rounds that still return blocking findings. Rounds count across the whole PR.
- During rounds, run only the checks a fix touched. Run the full local checks once, after the last round and right before the push.
- **Skill changes.** When a PR changes what a skill tells an agent to do (its `SKILL.md` or references, not a typo fix), review that skill with Claude Code's `skill-creator` skill too:
  - **When:** after the last local round, before the full local checks. A Fix it returns is fixed in a new local round, which counts toward the 3-round limit; then the full local checks run once, right before the push.
  - **What:** one pass of its eval loop, with 2 or 3 test prompts, comparing the changed skill against `main`'s copy (`git archive main skills/<name>` into a scratch folder), or against no skill for a new one. Run both from a directory with no project `.claude/`, so the symlinked working copy doesn't leak into the baseline. Skip its viewer and description optimization: a description change is a trigger change and goes in its own PR with the routing eval. For a `references/shared/` sync, review one skill that uses the file.
  - **Record:** pass rates and what the evals showed under Evidence; its findings and their classification under Review rounds.
  - **Unavailable** (no Claude Code, or no `skill-creator`): name it under Not verified, tell the maintainer, and don't mark the PR ready.
  - Run it again if a later fix changes what the skill tells an agent to do.
- **Agent instruction files.** When a PR changes `AGENTS.md` or `CLAUDE.md`, review that change with an instruction-file review too:
  - **When:** after the last local round, before the full local checks, as for the `skill-creator` review. A Fix it returns is fixed in a new local round, which counts toward the 3-round limit.
  - **What:** a fresh Claude Code session over the change, given the base and head SHAs, the `--stat` file list, and what the change is for, nothing from the authoring session. It reviews with this pack's `context-engineering` skill, plus `pr-review-and-merge-policy` when the change touches this Pull requests section.
  - **Record:** the skills used, the verdict, and the head SHA it covered under Evidence; its findings and their classification under Review rounds.
  - **Unavailable** (no Claude Code): name it under Not verified, tell the maintainer, and don't mark the PR ready.
  - Run it again when a fix, or a rebase that wasn't clean, changes `AGENTS.md` or `CLAUDE.md`. Other later commits and clean rebases don't need a new run.
- **PR review.** Codex is the default PR reviewer. The reviewer must run in a fresh session with no memory of the authoring session; it doesn't have to be a different model, so Codex may review a PR that Codex wrote. After pushing, comment `@codex review` on the PR, and post it again for every new head SHA, except after a clean rebase of a head Codex found clean (see Keeping open PRs current); a review covers only the commit it was run on. Skip the comment only if Codex is already reviewing this exact head.
- **Reading Codex's result.** Its reply names the reviewed commit; a verdict on an older commit doesn't count, unless that commit is linked to the head only by clean rebases (see Keeping open PRs current).
  - **Clean:** "Didn't find any major issues" on the current head SHA, or on an earlier head linked to it only by clean rebases, with no new inline comments. If the reply names no commit, it counts only when it came after the latest `@codex review` and nothing was pushed since, so it never carries over a rebase.
  - **Findings:** each inline comment is one finding, nits included. Take it back to the local rounds, weigh and classify it, fix forward, reply on its thread with the fixing commit SHA, resolve it, and post `@codex review` again on the new head.
  - **No review:** any other outcome (a reply asking to set up an environment, a usage-limit or error reply, or no reply) means no review ran. Tell the maintainer and don't merge.
- A clean review whose file list doesn't match the PR's diff is a failed review. Run it again.
- Record the rounds, and every declined or deferred finding with its reason, in the PR body.
- Answering review: ask about every unclear comment before changing anything; check each against the code; push back with evidence when it is wrong.

### Keeping open PRs current

Every squash merge moves `main` and leaves the other open PRs behind it. The agent working on an open PR checks that its branch still contains the `main` tip (`git fetch origin && git merge-base --is-ancestor origin/main HEAD`) when a session starts work on the PR, after another PR merges during the session, and before checking the merge gates. If it doesn't, rebase right away, not only at merge time:

1. Move the PR to draft.
2. Record the PR's pushed head as the old head: `git rev-parse origin/<branch>`. Local `HEAD` must equal it, so push or drop unpushed commits first. Rebase onto `origin/main`, then run the full local checks.
3. If a check fails, that is a Fix item: take it through the local rounds and commit the fix on top of the rebase.
4. Push once, whether or not there was a fix, with `git push --force-with-lease=<branch>:<old-head>`, so a push made since you recorded the old head is not overwritten.
5. Comment on the PR with the old and new head SHAs, the range-diff output, and the local check results.
6. Mark the PR ready once the raise checklist holds on the new head.
7. Comment `@codex review` for the new head SHA, unless the rebase was clean and the old head had Codex's clean verdict (directly or through earlier clean rebases).

A rebase is clean when all of these hold:

- It had no conflicts.
- `git range-diff origin/main <old-head> HEAD` shows every commit patch-identical (`=`).
- The full local checks pass on the new head with no fix.

After a clean rebase, Codex's clean review of the old head carries over to the new head. A head is linked to the reviewed one only by clean rebases when every rebase since has a rebase comment showing an all-`=` range-diff and passing checks. Anything else (a conflict, a changed commit, a fix, or no clean verdict on the old head) needs `@codex review` on the new head. A conflict that can't be resolved without a product or design choice is a Needs human item. The maintainer's approval for a human-only path covers the PR and carries over a clean rebase; a rebase that isn't clean needs it again.

### Merging

A PR merges only when all of these are true on its head commit:

- [ ] Codex's latest review is clean ("Didn't find any major issues") on this exact head SHA, or on an earlier head linked to it only by clean rebases.
- [ ] The branch contains the `main` tip: `git fetch origin && git merge-base --is-ancestor origin/main origin/<branch>`, with `origin/<branch>` at the PR's head SHA.
- [ ] No review thread is unresolved, and no review requests changes.
- [ ] The local checks passed on this commit.
- [ ] The `checks` CI job passed (not pending) on this head.
- [ ] Not a draft, and the title has no WIP or DO NOT MERGE marker.
- [ ] A change to `AGENTS.md` or `CLAUDE.md` had its instruction-file review run after the last change to either file, a clean rebase not counting as a change, and it came back clean or every finding was classified in the local rounds.
- [ ] A change to a human-only path has the maintainer's approval in this conversation or on the PR.

Who merges: the authoring agent, once the above holds. Merge pinned to the head the conditions above were checked on (after a clean rebase, the new head, not the one Codex reviewed), so a later push makes the merge fail: `gh api -X PUT repos/shangkuei/engineering-skills/pulls/<n>/merge -f sha=<head-sha> -f merge_method=squash`. An approval from an earlier conversation does not carry over to a new PR.

Merge method: squash only; the repository allows no other method, and the branch is deleted after merge.

Human-only paths: `.githooks/`, `scripts/`, `.claude/`, `.codex/`, `.agents/`, `.github/`, `AGENTS.md`, `CLAUDE.md`, `LICENSE`, `docs/licenses/`. These hold the checks and the rules themselves, so a change to them needs the maintainer even when Codex is clean.

Fix forward: a new commit on the same branch, with the PR back in draft until the fix is pushed and the raise checklist holds again on the new head. Don't amend pushed commits or force-push a branch under review, except to rebase onto `main`, and note the rebase in a PR comment. Never skip, disable, or bypass a check to get green.

Gaps the host can't enforce: agents push as the maintainer's account, so GitHub can't tell an agent's merge from the maintainer's, and the human-only paths rely on this file. The local rounds and the local checks are visible only through the PR body. CI covers only the deterministic checks, and it gates a merge only while `checks` is a required status check; the routing eval needs a signed-in Claude and runs only in the local pre-push hook, so a routing regression on `main` is caught locally or not at all. Prompt rebasing relies on the agent noticing that `main` moved; the "contains the `main` tip" gate is the backstop. A review carried over a clean rebase never saw the PR combined with what landed on `main`, and only CI's deterministic checks and the local checks guard against a semantic conflict there; that risk is accepted. The same holds for the instruction-file review: when `main` changed `AGENTS.md` or `CLAUDE.md` under a clean rebase, nothing re-checks the two rule edits against each other.
