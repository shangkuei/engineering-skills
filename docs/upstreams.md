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
