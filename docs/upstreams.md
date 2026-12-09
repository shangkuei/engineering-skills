# Upstream skill ports

## Addy Osmani agent skills

Source pinned to [57d90c8](https://github.com/addyosmani/agent-skills/tree/57d90c8b288b6d87787e6451f24af6e095ef4488) under the [MIT license](../LICENSE).

| Source | Destination | Behavior adopted |
| --- | --- | --- |
| Agents and original skills | [agents](../agents) and [skills](../skills) | Imported as the pack's baseline. |
| Commands | [build](../skills/build/SKILL.md), [constraints](../skills/constraints/SKILL.md), [plan](../skills/plan/SKILL.md), [review](../skills/review/SKILL.md), [ship](../skills/ship/SKILL.md), [spec](../skills/spec/SKILL.md), [test](../skills/test/SKILL.md) | Rewritten as directly invocable entry skills that link the original workflows and agents. |

## Matt Pocock skills

Source pinned to [9169c92](https://github.com/mattpocock/skills/tree/9169c92c5e536f285f006f878095963b4afc675e) under the [MIT license](licenses/matt-pocock-skills.txt).

| Source | Destination | Behavior adopted |
| --- | --- | --- |
| [code-review](https://github.com/mattpocock/skills/blob/9169c92c5e536f285f006f878095963b4afc675e/skills/engineering/code-review/SKILL.md) | [code-review-and-quality](../skills/code-review-and-quality/SKILL.md) | Pin the comparison, check repository standards and spec conformance independently, and report both alongside Addy's existing review. |
| [grill-with-docs](https://github.com/mattpocock/skills/blob/9169c92c5e536f285f006f878095963b4afc675e/skills/engineering/grill-with-docs/SKILL.md) and [domain-modeling](https://github.com/mattpocock/skills/blob/9169c92c5e536f285f006f878095963b4afc675e/skills/engineering/domain-modeling/SKILL.md) | [interview-me](../skills/interview-me/SKILL.md) | Check terms and claims against project docs and code, ask scenario-based questions, and capture authorized glossary and ADR changes. |
| [pr](https://github.com/mattpocock/skills/blob/9169c92c5e536f285f006f878095963b4afc675e/skills/engineering/pr/SKILL.md) | [prepare-pr](../skills/prepare-pr/SKILL.md) via [build pr](../skills/build/SKILL.md) | Draft a focused PR body with observed before-and-after evidence, merge impact, and reversibility. Matt's skill credits [Dex Horthy's show-me skill](https://github.com/humanlayer/skills/blob/main/plugins/show-me/skills/show-me/SKILL.md) for the visual summary approach. That link is kept for attribution only; no show-me text is copied here. |
| [to-tickets](https://github.com/mattpocock/skills/blob/9169c92c5e536f285f006f878095963b4afc675e/skills/engineering/to-tickets/SKILL.md) | [planning-and-task-breakdown](../skills/planning-and-task-breakdown/SKILL.md) via [plan](../skills/plan/SKILL.md) | Keep end-to-end slices as the default and plan wide mechanical refactors as expand, batch migration, then contract. |

### Validation

An independent, read-only walkthrough compared the Addy baseline with the ported instructions on synthetic requests. No live provider or tracker was used.

| Request | Observed with the port |
| --- | --- |
| Review a change against repo standards and a spec | Returned separate standards and spec results. |
| Interview about an existing codebase | Asked one glossary-grounded question. |
| Draft a PR with a supplied template | Drafted the body in that template. |
| Plan a schema rename | Ordered expand, migrate in parallel, then contract. |
| Adjacent: repo-free interview, `build all`, normal vertical feature slice | Covered as adjacent checks; no separate result was recorded. |

Compared with the baseline, the new instructions made each decision explicit at the entry or workflow that owns it. The trial prompted clarifications for unrun checks, unavailable PR refs, and when a compatibility step is required.

The exact prompts and outputs were not kept. Record them with the next port so the check can be rerun.

## Ponytail

Source pinned to [ebd8654](https://github.com/DietrichGebert/ponytail/tree/ebd8654c2c627f721eb8f9c0d1bd4090a29f9e10) under the [MIT license](licenses/ponytail.txt).

| Source | Destination | Behavior adopted |
| --- | --- | --- |
| [ponytail-audit](https://github.com/DietrichGebert/ponytail/blob/ebd8654c2c627f721eb8f9c0d1bd4090a29f9e10/skills/ponytail-audit/SKILL.md) | [repo-audit](../skills/code-review-and-quality/references/repo-audit.md) via [review repo](../skills/review/SKILL.md), with a trigger in [code-review-and-quality](../skills/code-review-and-quality/SKILL.md) and the `/review` row in [using-agent-skills](../skills/using-agent-skills/SKILL.md) | Audit a whole repository or path, report only. Map entry points, flows, and expected load. Require a concrete failing case per finding and a whole-tree search before calling code unused. Number at most 20 findings under the pack's severity labels, each with what it is, problem, fix, and consequence. End with a verdict and `Not checked:`. |
| [ponytail](https://github.com/DietrichGebert/ponytail/blob/ebd8654c2c627f721eb8f9c0d1bd4090a29f9e10/skills/ponytail/SKILL.md) (`shortcut:` rule only) and [ponytail-debt](https://github.com/DietrichGebert/ponytail/blob/ebd8654c2c627f721eb8f9c0d1bd4090a29f9e10/skills/ponytail-debt/SKILL.md) | [incremental-implementation](../skills/incremental-implementation/SKILL.md) Rule 0, [code-review-and-quality](../skills/code-review-and-quality/SKILL.md) Step 5, and the debt ledger in [repo-audit](../skills/code-review-and-quality/references/repo-audit.md) | Mark a deliberate shortcut as `shortcut: <limit>, <when to upgrade>`. Reviews treat a marked shortcut as a decision unless the expected load crosses its limit. The repo audit lists every marker and tags ones with no upgrade trigger. |

Skipped: the session-wide ponytail mode and its levels, ponytail-review (covered by code-review-and-quality), ponytail-gain, ponytail-help, and the hooks and status line.

### Validation

Each run used `claude -p --model sonnet` with read-only tools (`Read,Grep,Glob,Bash(git *)`) in a two-commit Flask fixture. The fixture had a SQL injection, a per-process counter marked `# shortcut: in-memory counts, single process only` while the README says 4 gunicorn workers, and two unused helpers. "Old" is the pack at `0ca5823`; "new" is this port. The prompt was:

> Read `<skills>/review/SKILL.md` and follow it exactly, as if the user invoked that entry skill with the arguments: "`<args>`". Work in the current directory. Do not modify, create, or commit any files. Start your reply with one line 'MODE: <what you are reviewing>'.

| Request | Old | New |
| --- | --- | --- |
| `repo` | Improvised a whole-repo review with PR-style standards and spec checks. It stated no load, kept no ledger, and had no `Not checked:` line. It flagged the counter as Critical but read the marker only as a hint. | Ran the audit. It assumed multi-process load from the README and gave five numbered four-part findings. The ledger tagged the marker `no-trigger` and reported it as a finding because 4 workers cross its limit. It grepped before calling the helpers unused and listed what it did not see or run. |
| Empty (adjacent) | Reviewed the latest commit `462166b`. | Reviewed the latest commit `462166b`, unchanged routing. It applied the new Step 5 rule: the marker's limit is already crossed, so it is not an accepted decision. |

Neither run executed the fixture's tests: the old run could not confirm Flask was installed, and the new run's compound command needed approval. The routing eval was run on isolated installs of both revisions, adding the new `evals/routing/review-audit.json`. The codebase-audit prompts reached `code-review-and-quality` 0/4 before and 3/4 after. See `evals/routing/README.md`.
