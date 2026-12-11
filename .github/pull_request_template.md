## Summary

<!-- What changed and why, in the pack's terms. -->

## Linked issues

<!-- Closes #… / Refs #…, or None. -->

## Evidence

<!-- Checks run and their results: shared-refs, unit tests, routing eval (base vs head) when a trigger changed, skill-creator pass rates (head vs main) when a skill's behavior changed. -->

## Review rounds

<!-- Local rounds run, then each declined or deferred finding with its reason. Codex rounds on the PR. -->

## Not verified

<!-- Anything you could not check, and why. None if everything was checked. -->

## Merge risk

<!-- Which skills or routing could change. What does a revert recover? -->

## Checklist

- [ ] One concern; within the size rule in AGENTS.md (or large with approval noted)
- [ ] Local checks passed once, after the last review round
- [ ] Changes a skill's behavior: skill-creator review recorded under Evidence
- [ ] Touches a human-only path: maintainer approval noted
- [ ] Changes `AGENTS.md` or `CLAUDE.md`: instruction-file review recorded under Evidence
- [ ] `checks` CI passed on the head SHA before merge
- [ ] Codex review clean on the head SHA, or on an earlier head linked to it only by clean rebases, before merge
