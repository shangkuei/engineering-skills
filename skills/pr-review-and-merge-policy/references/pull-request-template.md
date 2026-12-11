# PR template

Write this to `.github/pull_request_template.md` on GitHub, or `.gitlab/merge_request_templates/Default.md` on GitLab. If a template exists, add only the sections it lacks.

The sections follow the order a reviewer reads in and match what `prepare-pr` drafts. Keep every section in the body, even when its answer is "None".

```markdown
## Summary

<!-- What changed and why, in the project's terms. Open with one paragraph that
     can stand alone: a direct squash merge uses it as the commit body. -->

## Linked issues

<!-- Closes #… / Refs #…, or None. -->

## Evidence

<!-- Before and after on the same behavior: test output, screenshots, measurements.
     Name each check you ran. -->

## Not verified

<!-- Anything you could not check, and why. None if everything was checked. -->

## Merge risk

<!-- Who or what is affected. What does a revert recover? Anything a revert does not
     undo (migrations, published artifacts, sent messages)? -->

## Checklist

- [ ] One concern; no unrelated changes in the diff
- [ ] Required checks pass on the head commit
- [ ] Touches an owned path: owner review requested
- [ ] Changes `AGENTS.md` or `CLAUDE.md`: instruction-file review came back clean or its findings were closed (recorded under Evidence)
- [ ] Opened by an agent: the authoring session is not the reviewer
```

## Optional: class sweep for bug fixes

The review loop's weighing step asks whether a finding is one instance of a class. This section is where a `fix` PR answers that question with numbers.

A fix that repairs only the reported site leaves its siblings, and the next report looks like a new bug. For repositories that want fixes to cover the whole class, add this section to PRs whose title type is `fix`, and only those:

```markdown
## Class sweep

- Predicate: <a runnable selector for the class: a grep pattern, AST query, lint rule, or named check>
- Hits: <integer>
- Repaired: <integer>
- Guard: <the check that stops the class coming back, as a path or required-check name; or none, with a reason>
```

When `Repaired` is less than `Hits`, say on the next line which sites are out of scope and why. Numbers are the point: they can be checked, and a sentence of reassurance can't.

## Dependency bots

Bots such as Renovate write bodies from a fixed template. If the template is enforced by a check, exempt bots by an allowlist of author logins, one entry per bot with a reason, never by account type, so an unlisted bot gets no exemption.
