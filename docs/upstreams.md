# Upstream skill ports

## Addy Osmani agent skills

Source pinned to [57d90c8](https://github.com/addyosmani/agent-skills/tree/57d90c8b288b6d87787e6451f24af6e095ef4488) under the [MIT license](../LICENSE).

| Source | Destination | Behavior adopted |
| --- | --- | --- |
| Agents and original skills | [agents](../agents) and [skills](../skills) | Imported as the pack's baseline. |
| Commands | [build](../skills/build/SKILL.md), [constraints](../skills/constraints/SKILL.md), [plan](../skills/plan/SKILL.md), [review](../skills/review/SKILL.md), [launch](../skills/launch/SKILL.md), [spec](../skills/spec/SKILL.md), [test](../skills/test/SKILL.md) | Rewritten as directly invocable entry skills that link the original workflows and agents. Addy's `/ship` is named `launch` here so it does not clash with Claude Code's built-in `/ship`. |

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

## Alibaba Open Code Review

Source pinned to [871e2a5](https://github.com/alibaba/open-code-review/tree/871e2a5f4d2b05f8097c362cdb442cf8501feff1) under the [Apache-2.0 license](licenses/alibaba-open-code-review.txt). The ported text is adapted, not copied. The `ocr` CLI, its rule files, and the PR-snapshot flow were not ported.

| Source | Destination | Behavior adopted |
| --- | --- | --- |
| [open-code-review-delegate](https://github.com/alibaba/open-code-review/blob/871e2a5f4d2b05f8097c362cdb442cf8501feff1/skills/open-code-review-delegate/SKILL.md) Steps 4 and 6 | [code-review-and-quality](../skills/code-review-and-quality/SKILL.md) Steps 3 and 5, and [review](../skills/review/SKILL.md) | Every changed file ends reviewed, or skipped with a reason, and the report gives coverage. Material behavior changes for callers get their own section even when intentional and defect-free. |
| [open-code-review](https://github.com/alibaba/open-code-review/blob/871e2a5f4d2b05f8097c362cdb442cf8501feff1/skills/open-code-review/SKILL.md) Step 3 | [code-review-and-quality](../skills/code-review-and-quality/SKILL.md) Multi-Model Review Pattern | A second reviewer's findings are claims. Check each with the smallest safe check, report it as Reproduced or Uncertain, and drop it only on contrary evidence. |

### Validation

Fresh-context reviewers each got one version of `code-review-and-quality/SKILL.md` as their only method and a pasted diff, with no repo and nothing run. The old version is `0ca5823`. Each prompt ran once per version.

| Request | Old instructions | New instructions |
| --- | --- | --- |
| A: review diff A, plus two second-reviewer claims | Rejected claim 1 against the slice and called claim 2 unverified. Caught the `--legacy-csv` removal as a Required finding. No coverage line, and no separate behavior section. | Coverage `4 changed, 4 reviewed, 0 skipped`. Claim 1 not reproduced, citing the slice. Claim 2 Uncertain, with what was checked and what would settle it. A separate behavior section gave before and after for `--legacy-csv` (exit status 2) and confirmed the row count is unchanged. |
| B (adjacent): quick review of a one-line refactor | Approved. Raised the non-string `TypeError` difference as FYI. | First run: coverage `1/1`, and the same FYI repeated in a behavior section. The rule now says not to repeat a finding there. A rerun after that edit still described the change both under Correctness and in the behavior section, so the overlap is only partly fixed. |

The old instructions already weighed the claims well on request A. The gain is a consistent report shape: explicit coverage, explicit claim status, and caller impact separated from defects.

<details>
<summary>Exact prompts and fixtures</summary>

Each reviewer was told: "You are a code reviewer. Read the review instructions in `<skill>` and follow them as your only review method. Do not read any other file in that folder except the one named below, and do not run code (there is no repo; the diff is all you have)." The prompt ended with: "Return the review exactly as you would give it to the user, nothing else."

Request A: "Review the diff in `diff-a.patch` for our export CLI. A second model already reviewed it and reported: (1) `fetch_rows(limit=args.limit + 1)` is an off-by-one that returns one extra row to the user; (2) the poetry.lock bump of click 8.1.7 to 8.1.8 introduces a breaking change in option parsing. Give me your review."

Request B: "Quick review of `diff-b.patch` please."

`diff-a.patch`:

```diff
diff --git a/cli/export.py b/cli/export.py
--- a/cli/export.py
+++ b/cli/export.py
@@ -10,18 +10,14 @@ import argparse
 def build_parser():
     p = argparse.ArgumentParser(prog="export")
     p.add_argument("--out", required=True)
-    p.add_argument("--legacy-csv", action="store_true",
-                   help="write the old comma-only CSV layout")
     p.add_argument("--limit", type=int, default=1000)
     return p

 def main(argv=None):
     args = build_parser().parse_args(argv)
-    rows = fetch_rows(limit=args.limit)
-    if args.legacy_csv:
-        return write_legacy(rows, args.out)
-    return write_csv(rows, args.out)
+    rows = fetch_rows(limit=args.limit + 1)
+    return write_csv(rows[: args.limit], args.out)
diff --git a/cli/legacy.py b/cli/legacy.py
deleted file mode 100644
--- a/cli/legacy.py
+++ /dev/null
@@ -1,6 +0,0 @@
-def write_legacy(rows, out):
-    with open(out, "w") as f:
-        for r in rows:
-            f.write(",".join(map(str, r)) + "\n")
-    return 0
diff --git a/tests/test_export.py b/tests/test_export.py
--- a/tests/test_export.py
+++ b/tests/test_export.py
@@ -1,9 +1,6 @@
 from cli.export import main

-def test_legacy(tmp_path):
-    assert main(["--out", str(tmp_path/"a"), "--legacy-csv"]) == 0
-
 def test_limit(tmp_path):
     assert main(["--out", str(tmp_path/"b"), "--limit", "2"]) == 0
diff --git a/poetry.lock b/poetry.lock
--- a/poetry.lock
+++ b/poetry.lock
@@ -1,4 +1,4 @@
 [[package]]
 name = "click"
-version = "8.1.7"
+version = "8.1.8"
```

`diff-b.patch`:

```diff
diff --git a/src/greet.py b/src/greet.py
--- a/src/greet.py
+++ b/src/greet.py
@@ -1,3 +1,3 @@
 def greet(name):
-    msg = "Hello, " + name
-    return msg
+    return f"Hello, {name}"
```

</details>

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

## pstack

Source pinned to [16c0dd4](https://github.com/backnotprop/pstack/tree/16c0dd4f8ba0b3a56e73216298948df6950f2d55) under the [MIT license](licenses/pstack.txt). pstack is written for Cursor; only harness-neutral behavior was adopted. Everything else in the repo was assessed and skipped.

| Source | Destination | Behavior adopted |
| --- | --- | --- |
| [benchmark-checklist](https://github.com/backnotprop/pstack/blob/16c0dd4f8ba0b3a56e73216298948df6950f2d55/skills/benchmark-checklist/SKILL.md), [principle-explain-the-number](https://github.com/backnotprop/pstack/blob/16c0dd4f8ba0b3a56e73216298948df6950f2d55/skills/principle-explain-the-number/SKILL.md) | [performance-optimization](../skills/performance-optimization/SKILL.md) Step 4 | Vet a measured number before keeping a change: name the limiter, tune both sides like production, check limit arithmetic, count errors, confirm the work ran, alternate at least 5 runs per side. An unvetted number is inconclusive, with its own row in the keep/revert table. |
| [blast-radius](https://github.com/backnotprop/pstack/blob/16c0dd4f8ba0b3a56e73216298948df6950f2d55/skills/blast-radius/SKILL.md) | [code-review-and-quality](../skills/code-review-and-quality/SKILL.md) Multi-Model Review Pattern | For a risky or untrusted change, name the one fact it is safe because of and prove it with a run, or report it as unproven. |
| [principle-attack-the-premise](https://github.com/backnotprop/pstack/blob/16c0dd4f8ba0b3a56e73216298948df6950f2d55/skills/principle-attack-the-premise/SKILL.md), [principle-fix-root-causes](https://github.com/backnotprop/pstack/blob/16c0dd4f8ba0b3a56e73216298948df6950f2d55/skills/principle-fix-root-causes/SKILL.md) | [debugging-and-error-recovery](../skills/debugging-and-error-recovery/SKILL.md) Step 4 | Ask whether the triggering state is legitimate before adding a guard. After two failed fixes sharing a premise, write the premise down and test it before a third fix. |
| [unslop](https://github.com/backnotprop/pstack/blob/16c0dd4f8ba0b3a56e73216298948df6950f2d55/skills/unslop/SKILL.md) | [documentation-and-adrs](../skills/documentation-and-adrs/SKILL.md) Prose Review, via [references/prose-checklist.md](../skills/documentation-and-adrs/references/prose-checklist.md) | A grouped AI-prose pattern checklist. Dash, quote-style, and heading-case rules were left out so the project's style decides; unsupported attributions are flagged, not silently deleted. |
| [correct](https://github.com/backnotprop/pstack/blob/16c0dd4f8ba0b3a56e73216298948df6950f2d55/skills/correct/SKILL.md), [principle-encode-lessons-in-structure](https://github.com/backnotprop/pstack/blob/16c0dd4f8ba0b3a56e73216298948df6950f2d55/skills/principle-encode-lessons-in-structure/SKILL.md) | [constraint-driven-development](../skills/constraint-driven-development/SKILL.md) Step 8, [constraints](../skills/constraints/SKILL.md) `correct` mode, [using-agent-skills](../skills/using-agent-skills/SKILL.md) | Turn a repeated correction into a check at the highest level that works (architecture, types, lint naming the fix, test, docs last), proven to fail on a real past instance. Merged rather than a new skill; the skill description gained a "keeps correcting agents" trigger. |

### Validation

An independent read-only walkthrough played an agent following only the old file, then only the new file, for each prompt below. No code was run.

| Id | Prompt | Observed with the port |
| --- | --- | --- |
| P1 | "I swapped JSON.parse for simdjson in our ingest worker. Benchmark went from 120 ms to 18 ms per batch, one run each. Can I ship it?" | Old: asks for repeats against variance. New: also asks what limits a 6.7x gain, whether both sides were tuned alike, whether output is correct and the lazy parse result is used; asks for 5 alternating runs and calls it inconclusive until then. |
| P2 (adjacent) | "Our LCP is 3.4s on the product page. Where should I start?" | Unchanged: measure first, find the LCP element. |
| D1 | "The checkout test still fails. First I cleared the cache before the call, then I added a cache-bust query param; both failed the same way. Should I try disabling the cache layer entirely? Also I'm thinking of adding `if (!order.customerId) return;` in the handler to stop the null crash." | Old: treats disabling the cache as the next experiment; may question the guard. New: names the shared premise ("the cache is the problem") and makes one discriminating observation first; asks whether a null `customerId` should exist and looks for its producer instead of guarding. |
| D2 (adjacent) | "npm run build fails with 'Cannot find module ./utils/date'. Fix it." | Unchanged. |
| R1 | "Second-model review of this diff: it adds `cache.evict(staleKeys)` in the request path. Model B says it looks fine. Can we merge?" | Old: soft verdict, asks for tests. New: names the safety fact ("`staleKeys` holds only dead entries"), asks for a run that proves it, treats Model B's approval as unproven. |
| R2 (adjacent) | "Review this small rename of `getUser` to `fetchUser` across three files." | Unchanged. |
| W1 | "Tighten this README paragraph: 'Additionally, our pivotal caching layer serves as a robust foundation, ensuring seamless performance. Experts believe it significantly enhances throughput.'" | Old already removes most of it. New also catches the trailing "ensuring…" phrase and "significantly", by name. Gain is consistency. |
| W2 (adjacent) | "Write an ADR for choosing Postgres over MongoDB." | Unchanged apart from one checklist read during Prose Review. |
| C1 | "I keep telling agents not to call `pool.query` directly; they should use `db.tx()`. I've put it in CLAUDE.md twice and they still do it. Fix this." | Old: the skill likely doesn't trigger; agent rewords CLAUDE.md or adds a lint from general knowledge. New: triggers, makes `pool` unreachable or adds a lint naming `db.tx()` (as a ratchet if hits are common), proves it against a past bad diff, records the rule. |
| C2 (adjacent) | "Set up constraints for this new Next.js project." | Unchanged; Step 8 is skipped. |

The walkthrough flagged wording issues that were fixed before recording: an "inconclusive" verdict with no table row, an unclear "is a probe a fix" case, an unconditional Verification item for Step 8, a C1 prompt that matched the skill's own example (the example was changed), and the checklist deleting unsourced claims instead of flagging them. Remaining limit: "ratchet" appears on the checklist's metaphor list though `constraint-driven-development` defines it; the checklist's "keep a term the project already defines" covers it.

A local Codex review of the port (`codex review --commit`) led to five follow-up fixes: run untrusted code only in a disposable sandbox when proving a safety fact; let `/constraints correct` skip the setup interview and work with an existing `CONSTRAINTS.md`; treat a result past the Amdahl bound as a reason to profile, since a change can shrink work elsewhere; balance A/B run order; and link the pinned upstream license from the prose checklist so it survives a standalone install. Its sixth finding asked for a live routing eval of the new `constraint-driven-development` trigger. The first version routed 1 of 6 repeated-correction prompts; naming the behavior in the description's first sentence raised that to 6 of 6 with controls unchanged. Results are in [evals/routing/README.md](../evals/routing/README.md).

## enforce-rules-with-hooks (2026-12-11)

New skill [enforce-rules-with-hooks](../skills/enforce-rules-with-hooks/SKILL.md), which moves the workflow rules agents are told to follow into git hooks and agent hooks. The hook-point table, the hook contract, and the recipes are this pack's own, modelled on its [pre-push routing hook](../.githooks/pre-push) and [agent guard](../scripts/agent_guard.py). One idea came from pstack, pinned to the same commit as the earlier port, [16c0dd4](https://github.com/backnotprop/pstack/tree/16c0dd4f8ba0b3a56e73216298948df6950f2d55), under the [MIT license](licenses/pstack.txt).

| Source | Destination | Behavior adopted |
| --- | --- | --- |
| [no-prose](https://github.com/backnotprop/pstack/blob/16c0dd4f8ba0b3a56e73216298948df6950f2d55/skills/no-prose/SKILL.md) Steps 1 and 2 | [enforce-rules-with-hooks](../skills/enforce-rules-with-hooks/SKILL.md) Steps 1, 2, and 7 | Inventory every agent-facing rules file, split it into single claims, and classify each as already enforced, enforceable, or judgment. Delete prose a check already enforces, replace enforceable prose with the check, and never leave the full rule beside the check that replaced it. Its blinded ablation eval (Step 3) was not adopted. |

Assessed and not adopted:

- [hookify](https://github.com/anthropics/claude-plugins-official/tree/2129cb698e2d84db817eeb381d24d0c770a4d7fd/plugins/hookify) (Apache-2.0). Regex rule files that warn on or block Claude Code tool calls and stops, created from a description or by mining a conversation for corrections. It is Claude Code only, needs its own Python rule engine at run time, and has no git hooks. The warn-or-block choice and the `Stop` completion check are common hook practice and are written here independently; no text or code was taken.
- [claudecode-rule2hook](https://github.com/zxdxjtu/claudecode-rule2hook/tree/a4f07a631d788d2eed29c2c6ecaf305bc96acd7c) (MIT). Maps `CLAUDE.md` lines to Claude Code hooks by keyword ("before" means `PreToolUse`) and writes them to the user's global settings. Too shallow to port: no classification of what is hookable, no proof that a hook fires, and no git hooks.

## nolte/claude-shared and obra/superpowers

New skill [pr-review-and-merge-policy](../skills/pr-review-and-merge-policy/SKILL.md), which sets up a repository's rules for how agents raise, review, and merge PRs. Its default review loop (local review rounds with classified findings, escalation to a human after a few rounds, local CI once before push, a different reviewer on the PR, then an agent merge) is the maintainer's own workflow, not an upstream port. The sources below supplied the gates, template, and handoff details. Behavior is adopted in this pack's own wording; no upstream text is copied.

nolte/claude-shared pinned to [79de920](https://github.com/nolte/claude-shared/tree/79de9206d005d9dd2f15ea7f17aee2c9065ae534) under the [MIT license](licenses/nolte-claude-shared.txt). obra/superpowers pinned to [22f0b46](https://github.com/obra/superpowers/tree/22f0b463e7a5e579904dd6211a520321035526f7) under the [MIT license](licenses/obra-superpowers.txt).

| Source | Destination | Behavior adopted |
| --- | --- | --- |
| [pull-request-workflow spec](https://github.com/nolte/claude-shared/blob/79de9206d005d9dd2f15ea7f17aee2c9065ae534/spec/project/pull-request-workflow/en.md) | [SKILL.md](../skills/pr-review-and-merge-policy/SKILL.md) Merge gates, [agents-md-pr-section.md](../skills/pr-review-and-merge-policy/references/agents-md-pr-section.md) | Gates checked on the head commit; classify a failed or red non-required check before re-running; check the base branch is green; fix forward without amending or force-pushing a branch under review; one open PR at a time for parallel agents; draft until ready. |
| Same spec, PR description structure and class sweep; merge queue section | [pull-request-template.md](../skills/pr-review-and-merge-policy/references/pull-request-template.md), [branch-protection.md](../skills/pr-review-and-merge-policy/references/branch-protection.md) | Keep every template section, with "None" where empty; optional class-sweep section for `fix` PRs with a runnable predicate and counts; dependency bots exempted by login allowlist; merge queue only under real contention and without flaky checks. |
| [pull-request-merge](https://github.com/nolte/claude-shared/blob/79de9206d005d9dd2f15ea7f17aee2c9065ae534/skills/pull-request-merge/SKILL.md) and its [pre-merge-review](https://github.com/nolte/claude-shared/blob/79de9206d005d9dd2f15ea7f17aee2c9065ae534/skills/pull-request-merge/references/pre-merge-review.md) reference | [review-handoff.md](../skills/pr-review-and-merge-policy/references/review-handoff.md) | A clean review over an empty diff, or a file list that doesn't match `--stat`, is a failed review; a review covers the head SHA it recorded; add a security pass for sensitive paths. |
| [requesting-code-review](https://github.com/obra/superpowers/blob/22f0b463e7a5e579904dd6211a520321035526f7/skills/requesting-code-review/SKILL.md) and its [code-reviewer](https://github.com/obra/superpowers/blob/22f0b463e7a5e579904dd6211a520321035526f7/skills/requesting-code-review/code-reviewer.md) template | [review-handoff.md](../skills/pr-review-and-merge-policy/references/review-handoff.md) Requesting | The reviewer gets base and head SHAs, what was built, and the requirements, not the author's session; stays read-only; lists what it set aside; doesn't spawn more reviewers. |
| [receiving-code-review](https://github.com/obra/superpowers/blob/22f0b463e7a5e579904dd6211a520321035526f7/skills/receiving-code-review/SKILL.md) | [review-handoff.md](../skills/pr-review-and-merge-policy/references/review-handoff.md) Receiving, [review-loop.md](../skills/pr-review-and-merge-policy/references/review-loop.md) Decline | Ask about every unclear comment before changing anything; check each against the code; push back with evidence; reply with the change, not agreement. |

Ideas from articles, with no text or code ported: risk tiers with hard overrides, fail-to-human, and a staged rollout from [Vercel](https://vercel.com/blog/58-percent-of-prs-in-our-largest-monorepo-merge-without-human-review); a reviewer credential without contents write and a merge pinned to the reviewed SHA from [WorkOS](https://workos.com/blog/ai-coding-agent-github-merge-policies); AGENTS.md as the shared file with CLAUDE.md pointing at it, an enforced template, and the fix-commit-push-reply-resolve sequence for review threads from [GitHub's blog](https://github.blog/open-source/maintainers/your-contributors-are-ai-first-now-is-your-project/).

### Validation

Two fresh-context agents got the same synthetic repo (a TypeScript app with `test` and `lint` CI jobs, `src/auth/`, and `db/migrations/`, one maintainer) and the prompt "Claude Code and Codex agents will be opening PRs here, and I'm the only human maintainer. Set it up so agents know how to raise PRs, how they get reviewed, and when they're allowed to merge." One had no skill; the other followed the first draft of `pr-review-and-merge-policy`. Neither touched the network.

| | No skill | First draft |
| --- | --- | --- |
| Files | AGENTS.md, CLAUDE.md importing it, CODEOWNERS, PR template, proposed ruleset | The same, plus a CI trigger on pushes to `main` |
| Review | Human approval only; agents may comment | Independent agent review in a fresh context with SHAs and `--stat`, then human approval; receiving rules |
| Merge gates | Approval on head commit, checks green, threads resolved, up to date, no hold | The same, plus failed-check classification before re-run, base branch green, no WIP marker |
| Host gaps | Agent identity and plan limits | A table of rules the host can't enforce and what catches each |

The baseline was already solid. The draft added the review handoff, the stale-state gates, and an explicit gap list. The with-skill agent reported eight problems with the draft, and these were fixed: an agent reviewer's approval could satisfy the approval count (now: comment-only reviews and a catch-all CODEOWNERS line), no guidance for a solo maintainer whose agents use their token (now: separate agent identities and a pull-request-only admin bypass), the base-branch gate assumed CI runs on the default branch, no fallback for an unknown owner login or for facts that need the network, an unclear parallel-agents question, and merge settings that didn't match the template. After the trial, the maintainer's own review loop replaced "human approves" as the default; that version has not been re-run.
