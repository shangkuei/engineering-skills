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
