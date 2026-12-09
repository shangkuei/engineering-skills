---
name: review
description: Review proposed changes across correctness, readability, architecture, security, and performance, or audit a whole repository or path with repo.
disable-model-invocation: true
---

# Review the change

When the first argument is `repo`, read [code-review-and-quality](../code-review-and-quality/SKILL.md) and its [repo-audit](../code-review-and-quality/references/repo-audit.md) reference from this pack, using the real path of this file if installed through a symlink. Audit the path given after `repo`, or the whole repository when none is given. Return that report, change no code, and end this invocation.

Read [code-review-and-quality](../code-review-and-quality/SKILL.md). Use the requested comparison. If none was specified, review staged changes when present, otherwise review the latest commit. Read the affected code, tests, and spec.

1. Review correctness, including edge cases and adequacy of tests.
2. Review readability and consistency with repository conventions.
3. Review architecture, including boundaries and abstractions.
4. Review security defensively using [security and hardening](../security-and-hardening/SKILL.md).
5. Review performance using [performance optimization](../performance-optimization/SKILL.md) where applicable.

Also run the base skill's separate standards and spec checks, and report each result on its own, including when one has no findings or no source. Report file coverage, and list behavior changes for callers in their own section.

Report verified locations and a concrete fix for actionable findings. Use the severity categories Critical, Required, Optional, and Nit. Apply fixes or post review comments only within the user’s authorization.
