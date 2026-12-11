---
name: prepare-pr
description: Drafts a pull request body from the full branch comparison, with a summary, before-and-after evidence, and merge risk and reversibility. Use when asked to write, draft, or update a PR description, or through `/build pr`. Not for commit messages, branching, or the git mechanics of opening a PR (use git-workflow-and-versioning).
---

# Prepare a pull request

Use the requested base and head, or read them from the existing PR if one was supplied. Resolve both before drafting. For a new PR with no specified base, use the project's documented target or default branch if it is clear. Review the full branch diff from the merge base and record the refs. If the comparison is unavailable, identify what is missing and attribute any supplied diff or results to their source. Use the project's PR template when present and map the following material into its sections.

- **Summary.** Use the project's terminology. Open with one paragraph that stands alone: what changed and why, in plain sentences, with no headings, lists, links to other sections, or references to "below". A direct squash merge uses that paragraph as the commit body on the default branch, so it should read correctly in `git log` without the rest of the PR. Keep trailers and session links out of that paragraph; where the project requires trailers, whoever merges adds them back to the commit. After it, add detail, and a small diagram, call tree, or diff sketch if it makes the change easier to understand.
- **Evidence.** Pair the observed before and after on the same behavior, using screenshots, test output, or measurements as appropriate. Identify the check or link the artifact. If a side was unavailable or a check went unrun, say so. Include any verification limits relevant to merging.
- **Merge risk.** Name the affected users, callers, or data. State what reverting recovers and identify any effects that require a migration, restore, or separate remediation.

Return the PR body. Open or update a PR only when the user authorized that action. Follow the project's publishing workflow.
