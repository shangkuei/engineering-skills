---
name: build
description: Build the next pending task, run an approved plan with auto or all, or prepare a pull request body with pr.
disable-model-invocation: true
---

# Build incrementally

When the first argument is `pr`, read [prepare-pr](../prepare-pr/SKILL.md) from this pack using the real path of this file if installed through a symlink. Return the PR draft from that workflow and end this invocation.

Read [incremental-implementation](../incremental-implementation/SKILL.md) and [test-driven-development](../test-driven-development/SKILL.md).

## Default mode

Select the next pending task. Read its acceptance criteria and relevant implementation. Write a failing behavior test, implement the minimum change that passes, then run the regression suite and build checks. Mark the task complete when verified. Commit when the user authorized commits. Stop after the selected task.

## Auto mode

Use this mode when the invocation begins with `auto` or `all`.

1. Resolve an approved spec from the project root, `docs/SPEC.md`, or `spec/`. Prefer the matching unapplied delta spec for follow-up work. Ask when more than one pending delta could apply or no suitable spec exists.
2. Check `git status --porcelain` and identify unrelated uncommitted work. Resolve any conflict before proceeding.
3. If a plan exists, check its recorded `Source spec:` before edits and reuse it only if it names the selected spec. Surface missing or mismatched provenance for a decision. Otherwise prepare a plan using [plan](../plan/SKILL.md) and record its `Source spec:`.
4. Present the full plan and await explicit approval. Include any intended per-task commits in that request. An approved run continues between tasks within the approved scope. When plan commits are authorized, commit a newly generated plan separately before implementation.
5. Execute in dependency order using the default verification cycle for every task. If commits were authorized, stage only that task and its completion record and commit it separately.
6. Pause for unresolved failures, an ambiguous spec, or an irreversible or high-risk step that requires separate approval. Use [debugging](../debugging-and-error-recovery/SKILL.md) for failures and [doubt-driven development](../doubt-driven-development/SKILL.md) when a high-stakes decision depends on unverified assumptions. Resume from the next pending task after the blocker is resolved.
7. Report completed tasks, verification, commits made, and remaining gaps.
