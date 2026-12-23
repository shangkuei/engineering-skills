---
name: enforce-rules-with-hooks
description: Audits the rules agents are told to follow in AGENTS.md, CLAUDE.md, rules folders, and agent memory, and moves each one a machine can decide into a git hook (pre-commit, commit-msg, pre-push) or an agent hook (Claude Code, Codex, or Antigravity PreToolUse, PostToolUse, Stop), leaving prose only for judgment calls. Use when the user wants rules enforced by hooks instead of trusted to the agent, asks which AGENTS.md or memory rules could be hooks, wants a git hook or an agent hook for a workflow rule (commit format, protected paths, no --no-verify, no push to main, run checks before saying done), or sees agents skip a written workflow rule. Not for a mistake in the code itself, such as a banned import, type, or pattern (use constraint-driven-development), choosing quality thresholds (use constraint-driven-development), writing a repo's PR and merge rules (use pr-review-and-merge-policy), or CI pipelines (use ci-cd-and-automation).
---

# Enforce Rules with Hooks

## Overview

A rule in `AGENTS.md`, `CLAUDE.md`, or an agent's memory works only when the agent reads it, remembers it, and chooses to follow it. Nothing fails when it doesn't. A hook runs every time, for every agent and every human, and its error message arrives at the moment the rule is broken.

Most rules files mix three kinds of line: some restate what a check already enforces, some describe a fact a script could decide, and some need judgment. This skill sorts them, moves the second kind into hooks at the earliest point that can see the violation, proves each hook fails on a real violation, and shrinks the prose to what no hook can check.

This is the workflow-rule half of turning lessons into structure. A mistake in the code itself (a banned import, a missing type, an unsafe pattern) belongs in architecture, types, a lint, or a test, which is `constraint-driven-development` Step 8. A rule about how the work is done (commit messages, branches, protected paths, what an agent may run, when it may say it is finished) has no code to put it in, so it goes in a hook.

## When to Use

- The user asks to enforce `AGENTS.md`, `CLAUDE.md`, or memory rules with git hooks or agent hooks
- The user asks which of their rules could be hooks
- An agent skipped a written workflow rule: committed with the wrong message format, edited a path only humans may change, pushed with `--no-verify`, merged without the required review, or said it was done without running the checks
- A rule lives only in one agent's memory and other agents and humans keep breaking it

**When NOT to use:**

- The rule is about the code's content. Use `constraint-driven-development` Step 8, which puts it in architecture, types, lint, or a test.
- The user wants thresholds chosen (coverage, performance, accessibility). Use `constraint-driven-development`.
- The user wants PR, review, and merge rules written. Use `pr-review-and-merge-policy` first, then this skill for the parts of that policy a hook can check.
- The check belongs only in CI. Use `ci-cd-and-automation`. A hook is a fast local copy of a CI check, never its replacement.

## The Process

### Step 1: Inventory the rules

Read every place an agent takes rules from, in the repo and outside it:

| Source | Where |
|--------|-------|
| Repo instruction files | `AGENTS.md`, `CLAUDE.md` (and the files they import), `CONTRIBUTING.md`, `.github/copilot-instructions.md` |
| Rules folders | `.claude/rules/`, `.cursor/rules/`, nested `AGENTS.md` files |
| Agent memory | Claude Code auto-memory and project memory, Codex and Antigravity memory, any memory store the harness offers. Ask the user to point at memory you cannot read. |
| Hooks already present | `core.hooksPath`, `.git/hooks/`, `.githooks/`, `lefthook.yml`, `.pre-commit-config.yaml`, `.husky/`, `simple-git-hooks` in `package.json`, `.claude/settings.json`, `.codex/hooks.json` |
| Checks already present | CI workflows, lint and formatter configs, `CONSTRAINTS.md` |

Split each file into single claims. "Use conventional commits and keep PRs under 1,000 lines" is two rules.

A rule found only in memory is a rule other agents and every human never see. If it should bind everyone who works in the repo, it moves to the repo, as a hook or as a line in the instruction file. If it is the user's personal preference, it stays personal: a user-level hook (`~/.claude/settings.json`, `~/.codex/hooks.json`) or the memory entry.

### Step 2: Classify each rule

Give every claim exactly one class:

| Class | Test | What happens to it |
|-------|------|--------------------|
| **Already enforced** | An existing hook, lint, compiler check, or CI job fails when the rule is broken | Delete the prose, or cut it to one line naming the check |
| **Hookable** | A script can decide it from what a hook sees (Step 3), with no judgment and almost no false positives | Write a hook (Steps 4 to 6), then replace the prose |
| **Partly hookable** | A mechanical half can be checked and a judgment half cannot ("review every finding before merging": a hook can require the review ran, not that it was weighed) | Hook the mechanical half; keep a short line for the judgment half |
| **Code rule** | It is about the content of the code, not the workflow | Hand it to `constraint-driven-development` Step 8 |
| **Judgment only** | Deciding it needs reading intent or weighing trade-offs | Keep it as prose, with one example of the failure |

Be strict about "hookable". A hook that fires on legitimate work teaches everyone to bypass it, and then it guards nothing. If a rule's check would be wrong more than rarely, make it a warning (Step 5) or leave it as prose.

Show the user the classified list before writing hooks. It is short, and they decide which hooks are worth having. When no one can answer (a headless or scheduled run), go ahead with the hookable rules and put the list in the report.

### Step 3: Pick the earliest hook that can see the violation

| The rule is about | Hook point | Layer |
|-------------------|-----------|-------|
| The commit message (format, issue key, trailers) | `commit-msg` | Git |
| What is being committed (protected paths, secrets, file size, generated files edited by hand, a file changed without its pair) | `pre-commit` | Git |
| What is being pushed (target branch, branch name, tests or evals passing for the pushed commits) | `pre-push` | Git |
| A command the agent is about to run (`git push --no-verify`, `git push --force` to `main`, `gh pr merge` before review, a hooks-path override) | `PreToolUse` on the shell tool | Agent |
| A file the agent is about to edit (paths only humans change, lockfiles, generated output) | `PreToolUse` on edit tools, plus a `pre-commit` backstop | Agent and git |
| Fast feedback after an edit (format, type check of the touched file) | `PostToolUse` on edit tools; it reports but cannot undo | Agent |
| The agent saying it is done without something (checks run, tests added, checklist updated) | `Stop` | Agent |

Git hooks are the floor. They run for humans and for every agent, whatever harness it is. Add an agent hook when the rule concerns something git never sees (a command, an edit before it is committed, the end of a turn), when catching it before the tool call saves real work, or to stop an agent from skipping the git hook. An agent hook that duplicates a git hook names that hook in its message.

### Step 4: Install with the repo's hook manager

Detect the manager before writing anything (Step 1 listed where to look), and add to it:

- **lefthook, pre-commit, husky, or simple-git-hooks present:** add the hook there. Two managers both set `core.hooksPath`, one silently wins, and the other's hooks stop running.
- **None present:** put executable scripts in `.githooks/` and enable them with `git config core.hooksPath .githooks`. That setting is not cloned, so write the command into the setup section of `README.md` or `AGENTS.md`, and add an agent hook that blocks a commit or push while it is unset and names the command to run, rather than changing git config silently. Never override a `core.hooksPath` that is already set; report it to the user instead.

Agent hooks go in the project's committed settings so every session gets them: `.claude/settings.json` for Claude Code, `.codex/hooks.json` for Codex, `.agents/hooks.json` for Antigravity. Wire every harness the repo uses to the same script. Templates for each are in [references/hook-recipes.md](references/hook-recipes.md).

**Install order.** When the hooks block changes to protected paths (Step 5), they also block the agent from changing their own files and the instruction files once they are on. Write and prove the hooks (Steps 5 and 6), shrink the prose (Step 7), and only then switch them on: wire the agent hooks and set `core.hooksPath` last. Hand the commit of the protected files to the user. A protected-path `pre-commit` needs a way for a human to commit anyway, such as an `ALLOW_PROTECTED=1` variable that the agent guard refuses to let an agent set (see the recipes). Where protected paths only need approval rather than a block, a `pre-push` note is enough and none of this applies.

### Step 5: Write each hook to this contract

- **One rule, one check.** A script per rule, or one script with a function per rule, so a rule can be dropped without touching the others. Put scripts in the repo (`scripts/hooks/`, `.githooks/`), not inline in JSON.
- **The message names the rule and the fix.** "Commit subject must start with a type such as `feat:` or `fix:`. Got: `updated stuff`." The agent reads it and corrects itself; a bare "failed" sends it looking for a way around.
- **Block or warn, chosen on purpose.** Block when false positives are near zero and the cost of the violation is real. Warn when the check is a heuristic: a git hook prints and exits 0, but an agent hook's plain output on exit 0 never reaches the model, so warn an agent through the harness's JSON output or `PostToolUse` feedback (see the recipes). Record which in the rules table (Step 7).
- **Fail closed on blocking rules.** If the check cannot run (no merge base, a missing tool, unreadable input), say so and block; an error must never read as a pass. Agent hooks need care here: any exit code other than 0 or 2 lets the tool call run, so catch every exception and exit 2. For a warning, say it could not run and continue.
- **Protect the hooks themselves.** Put the hook scripts and their wiring (`.githooks/`, the scripts folder, `.claude/`, `.codex/`, the hook manager's config) on the protected-path list, or an agent blocked by a hook can edit the hook.
- **Match classes, not spellings.** Git flags take abbreviations (`--no-verify` is also `--no-veri`, and `-n` on a commit), config keys ignore case, and the same bypass has several routes (`-c core.hooksPath=`, `GIT_CONFIG_*`, `--config-env`, and a hook manager's own switch such as `LEFTHOOK=0`, `HUSKY=0`, or `SKIP=`). Match the class case-insensitively and test each spelling.
- **Stay fast.** `pre-commit` and `PreToolUse` run on every commit or tool call: keep them under a second or two. Slow checks go to `pre-push` or CI.
- **Answer in each harness's form.** In Claude Code and Codex, exit 2 with the reason on stderr blocks a `PreToolUse` call and, on `Stop`, makes the agent continue with the reason as its next instruction. Antigravity reads a JSON decision on stdout instead (`deny` for a tool call, `continue` at `Stop`). On `PostToolUse` the tool already ran, so a hook can only report. A `Stop` hook must let the agent stop once it has already been sent back (`stop_hook_active`, or `continuationActive` in Antigravity), or it loops.
- **Say what it is.** A hook is a guard against habit and forgetting, not a security boundary. Anyone can delete it or pass a flag around it. Write that in the script's header, and block whole classes of bypass you know about without chasing deliberate ones.

### Step 6: Prove each hook

A hook nobody has seen fail is a hook nobody knows works. For each one:

1. **Fails on a real violation.** Replay a past instance from history (`git log` for a bad commit message, an old diff that touched a protected path) or reproduce one. For an agent hook, pipe the JSON the harness sends into the script and check exit 2 and the message.
2. **Passes on a clean control.** A good commit, an allowed path, an ordinary command, and the near misses that look like a violation but aren't (a commit message or branch name that mentions the banned flag). Prove the hooks in a scratch clone with them switched on, since Step 4 switches them on in the real repo last.
3. **Blocks each bypass spelling** it claims to cover.
4. **Fails closed** when its input is missing or malformed, if it blocks.

Keep the cases as unit tests when the hook has parsing logic, next to the repo's other tests, so a later edit to the hook can't quietly break it.

### Step 7: Shrink the prose and record what enforces what

- Replace each hooked rule with one line naming its hook, or delete it when the hook's message says everything. Keep the reason when it helps an agent with the judgment half.
- Keep judgment-only rules short, each with an example of the failure.
- Update or remove the memory entries the hooks replaced, so memory doesn't contradict the repo.
- Add a table to `AGENTS.md` (or `CONSTRAINTS.md` if the project has one): rule, hook, layer, block or warn. The next agent then knows a rule is enforced and does not try to route around the check.
- State how to enable the git hooks in a fresh clone.

Report every rule with its class, the hook written for it (or why none was), and the evidence from Step 6.

## Common Rationalizations

| Excuse | Reality |
|--------|---------|
| "It's already in AGENTS.md" | Then the agent read it and broke it anyway, or never read it. A line can't fail; a hook can |
| "A hook for this is overkill" | A ten-line `commit-msg` script costs less than one review comment about the format |
| "Agents can bypass hooks with --no-verify" | So block `--no-verify` in an agent hook. The goal is to stop habit, not a determined adversary |
| "We'll put it in CI instead" | CI fires after the push, when the agent has moved on. Run the same command locally and in CI |
| "This rule needs judgment, but a regex gets most cases" | A hook that's wrong some of the time gets bypassed all of the time. Warn, or keep it as prose |
| "I'll add the agent hook; git hooks are redundant" | The agent hook covers one harness. Humans and every other agent need the git hook |

## Red Flags

- A blocking hook fires on legitimate work and someone starts passing `--no-verify`
- A hook's message says only "failed" or "not allowed", with no fix named
- A second hook manager was installed next to an existing one
- A hook was written but never seen failing on a real violation
- The rule stays in full in `AGENTS.md` beside the hook that now enforces it, so the two drift
- A `Stop` hook with no exit for the second stop, so the agent loops
- A slow check (full test suite, network calls) in `pre-commit` or `PreToolUse`
- `core.hooksPath` was overwritten without asking

## Verification

- [ ] Every rule from the inventory has one class, and the user saw the list before hooks were written
- [ ] Each hook uses the repo's existing manager, or `.githooks/` with `core.hooksPath` when there was none
- [ ] Each hook was seen to fail on a real or reproduced violation, pass a clean control, and block every bypass spelling it claims
- [ ] Each blocking hook fails closed when it can't run
- [ ] Each message names the rule and the fix
- [ ] Agent hooks are wired for every harness the repo uses, sharing one script
- [ ] Hooked rules are cut to a line naming the hook, and memory entries they replaced are updated
- [ ] The rules table lists rule, hook, layer, and block or warn, and a fresh clone's setup step enables the git hooks

## See Also

- `constraint-driven-development` — Step 8 for mistakes in the code itself; its floor guard is a ready-made `pre-push` check
- `pr-review-and-merge-policy` — writes the PR rules this skill can then enforce in part
- `context-engineering` — keeping the prose that remains short and well placed
- `ci-cd-and-automation` — running the same checks again in CI
