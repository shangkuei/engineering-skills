---
name: launch
description: Run launch checks and combine code, security, and test specialist reviews into a go/no-go decision with rollback steps.
disable-model-invocation: true
---

# Assess launch readiness

Read [shipping-and-launch](../shipping-and-launch/SKILL.md). Start from the requested change and establish its scope and available verification. For a readiness assessment, keep source and test files read-only unless the user also asks for fixes.

## Specialist checks

For a production-bound change, run these reviews independently and in parallel when the host supports delegation. Give each reviewer the intended outcome and relevant file paths. Resolve this skill through any install symlink before locating the persona files.

- [Code reviewer](../../agents/code-reviewer.md) checks correctness, readability, architecture, security, and performance.
- [Security auditor](../../agents/security-auditor.md) performs defensive risk assessment.
- [Test engineer](../../agents/test-engineer.md) checks happy paths, error paths, and applicable edge cases and concurrency.

Use project-configured personas where available, then the included personas. Ask each specialist to report evidence without editing source or tests, and keep delegation with the main agent. With no delegation capability, make separate passes in the main session and identify that limitation in the decision. Use the [included orchestration guide](../doubt-driven-development/references/shared/orchestration-patterns.md) for coordination details. Skip the specialist passes only when the change affects at most two files, the diff has fewer than 50 lines, and it touches none of auth, payments, data access, or configuration.

## Decision and rollback

Synthesize the results. Cover code quality, security, performance, accessibility, infrastructure, and documentation. Use the [accessibility checklist](../shipping-and-launch/references/shared/accessibility-checklist.md) where relevant. Resolve duplicate findings and state which checks actually ran.

Return GO or NO-GO with blockers, recommended fixes, acknowledged risks, and the specialist findings. A GO needs rollback triggers, exact recovery steps, and a recovery-time target. Treat Critical findings as NO-GO unless the user explicitly accepts the risk. Treat high security findings as blockers.

Commit, push, post, merge, or deploy only when explicitly authorized. Report the release decision separately from any live delivery result.
