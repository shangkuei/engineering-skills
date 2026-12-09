---
name: constraints
description: Agree and enforce a project quality bar, or run its check, guard, ratchet, or correct mode.
disable-model-invocation: true
---

# Define or check project constraints

Read [constraint-driven-development](../constraint-driven-development/SKILL.md).

| Invoked mode | Action |
| --- | --- |
| No subcommand | Inspect existing tooling and constraints. Ask at most four focused questions about dimensions, warn versus block, targets, and check cost. Record accepted rules, commands, execution stages, and exceptions in `CONSTRAINTS.md`. |
| `check` | Run the configured checks on the current change and report what passed or failed. |
| `guard` | Check the diff for weakened thresholds, skipped or deleted tests, new suppressions, unfinished stubs, and new exceptions. |
| `ratchet` | Measure the current value and record the agreed floor against regressions. |
| `correct` | Go straight to Step 8, without the setup interview. Turn a mistake agents keep repeating into a check at the highest level that works (architecture, types, lint, test, docs last), proven to fail on a real past instance. |

Use existing checks and tools where available. Where setup is in scope, choose the necessary project tools and map a quick edit check, a task check, and a full CI check by cost. Use the project's agent instruction file to point to the constraints. Verify enforcement with relevant examples from the base skill and report checks still missing.
