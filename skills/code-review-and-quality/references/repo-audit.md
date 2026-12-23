# Whole-Repository Audit

Use this when the request is to audit a codebase, package, or folder rather than a change. It applies the five axes from [SKILL.md](../SKILL.md) to code as it stands. It reports only and changes no code.

Adapted from [ponytail-audit](https://github.com/DietrichGebert/ponytail/blob/ebd8654c2c627f721eb8f9c0d1bd4090a29f9e10/skills/ponytail-audit/SKILL.md) by DietrichGebert, MIT license; see the [upstream license](https://github.com/DietrichGebert/ponytail/blob/ebd8654c2c627f721eb8f9c0d1bd4090a29f9e10/LICENSE).

## 1. Map first

- Audit the path the user names. With no path, audit the whole repository.
- Read the README, build and deploy config, dependency manifest, entry points (main, routes, handlers, jobs, CLI commands), and tests.
- Find the expected load: one person running a script, or many users and processes at once. Judge scale against that load and state it in the report.
- Trace the main flows end to end: where data enters, what is stored, and what leaves. Read in full the paths that handle user input, money, auth, data writes, background jobs, and state shared between processes.
- In a large repository, go deep where a mistake costs most instead of reading file by file. Record what you did not read.

## 2. Look for

Use the five axes, with these repository-level checks added:

1. **Correctness:** callers that disagree with what a function returns, and the same rule implemented differently in two places.
2. **Security and data loss:** use [shared/security-checklist.md](shared/security-checklist.md). Include swallowed errors, writes in the wrong order, and missing transactions.
3. **Scale at the expected load:** check-then-write races, work repeated by every process, collections that only grow, a query per item, and per-process state that must be shared.
4. **Missing tests:** risky logic (a branch, a parser, money, security, data writes) with no test that fails when it breaks. Name one good test, not a coverage target.
5. **Performance:** report large slowdowns as findings. Report small wins as Optional.
6. **Code that should not exist:** dead code, unused options and config, duplicate helpers (name the one to keep), a dependency the standard library replaces, an abstraction with one implementation, near-copies that must change together, and a function doing several unrelated jobs. Split by job, never by line count.

Also list the debt ledger. A deliberate shortcut is marked with a one-line comment, `shortcut: <the limit>, <when to upgrade>`. Find every marker with
`git grep -nE '(#|//|/[*]|--) ?shortcut:'`. Show each as `<file>:<line>, <limit>, <upgrade trigger>`. Tag a marker that names no upgrade trigger `no-trigger`.

## 3. Check before reporting

- Every finding needs a concrete case: this input or situation produces this wrong result. With no case, it is not a finding.
- Before calling code unused, search the whole tree, including tests, fixtures, config, and string or dynamic references.
- A `shortcut:` marker that names its limit is a decision, not a finding, unless the expected load already crosses that limit.
- Propose the smallest fix that works. Prefer fixes that delete code. Do not add layers, frameworks, or config the problem does not need.
- Leave out style preferences and vague worries.

## 4. Report

Write for a reader who has never seen this code. Define a technical term the first time you use it.

1. `What this repo does:` in two or three sentences, and the load you assumed.
2. Findings grouped by the severity labels from [SKILL.md](../SKILL.md) Step 5, most important first, skipping empty groups. Number them across all groups so the user can say "fix 2 and 5". Report at most 20 and say how many smaller ones you left out. Give each finding a title with its location and four short parts:
   - **What this is:** what the code is for.
   - **Problem:** the concrete case.
   - **Fix:** the smallest change.
   - **If we skip it:** the consequence.
3. The debt ledger, ending with `<N> markers, <M> with no trigger.`, or `No shortcut markers.`
4. `Verdict:` one line, either healthy or what to fix first.
5. `Not checked:` the parts you did not read or could not run.

When nothing is found, report what the repo does, `Healthy. Nothing to fix.`, and one line on what you checked.
