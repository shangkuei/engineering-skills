---
name: plan
description: Turn an agreed spec into dependency-ordered vertical slices with acceptance checks and phase checkpoints.
disable-model-invocation: true
---

# Plan the work

Read [planning-and-task-breakdown](../planning-and-task-breakdown/SKILL.md). Inspect the spec and codebase before making planning changes.

1. Map dependencies and follow the base skill's slicing rules for features and wide refactors. Give every task observable acceptance criteria and a verification step. Put checkpoints between phases.
2. Check existing `tasks/plan.md` and `tasks/todo.md`. When they contain unchecked work for a different change, surface the conflict and wait for the user's decision before overwriting either file.
3. Save the plan and task list using the base skill's conventions. If the project specifies a tracker and the user authorizes publishing, create one item per task, record dependencies there, and link the items from the plan.
4. Present the plan for review. Code changes belong to the subsequent build workflow.
