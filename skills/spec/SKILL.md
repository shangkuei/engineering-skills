---
name: spec
description: Draft a new specification, or a delta spec for a change to a shipped one, and get it approved before implementation.
disable-model-invocation: true
---

# Define what to build

Read [spec-driven-development](../spec-driven-development/SKILL.md) and use its specification and approval process.

1. Read the relevant spec, existing behavior, and project decisions. For new work, clarify the goal, users, acceptance criteria, technical constraints, and boundaries. Cover the six core areas defined by the base skill.
2. For multiple independently testable capabilities, present a capability map with module IDs, dependencies, and order for approval before specifying the modules.
3. Save a new spec in the project's existing specification system, or default to root `SPEC.md`. For a change to an existing spec, preserve the baseline and write a delta such as `SPEC-<change-slug>.md` using the base skill's evolution rules.
4. Present the draft and wait for approval before downstream implementation.
