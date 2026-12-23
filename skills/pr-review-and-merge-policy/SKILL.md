---
name: pr-review-and-merge-policy
description: Sets up a repository's pull request policy for AI coding agents, writing down how agents raise a PR, how each PR gets reviewed, and when it may merge, then installing it as an AGENTS.md section, a PR template, CODEOWNERS, and branch protection. Use when bootstrapping a new repo that agents will open PRs in, when the user wants PR, review, or merge conventions or a merge policy for agents, when deciding whether agents may approve or merge their own PRs or which PRs can skip human review, or when agent PRs keep arriving oversized, self-reviewed, or merged before checks pass. Not for drafting one PR's body (use prepare-pr), opening or pushing a single PR (use git-workflow-and-versioning), reviewing a specific diff (use code-review-and-quality), or setting quality thresholds and checks (use constraint-driven-development).
---

# PR Review and Merge Policy

## Overview

An agent that can push a branch will open pull requests. Without written rules, every session invents its own answers to three questions: what a PR must hold before it is raised, who or what reviews it, and what must be true before it merges. The answers drift between sessions, and the one that matters most, "may I merge this?", gets decided by whichever agent holds the branch.

This skill writes those answers down once, in files every agent harness reads, and backs the merge rule with host settings so it holds even when an agent ignores the prose. The output is a policy for the repository. To act on one PR, use the skills named in the description.

## When to Use

- A new repository that agents (Claude Code, Codex, Cursor, a CI bot) will contribute to
- The user asks for "PR rules", "review process", "merge policy", or "when can the agent merge"
- Agents self-approve, merge on stale or red checks, or open 2,000-line PRs, and the user wants it to stop
- A team wants some PRs to merge without a human and needs a rule for which ones

**When NOT to use:**

- The repository already has a PR policy and the user isn't changing it. Read it and follow it.
- Scratch repos where nobody reviews anything.
- The user wants numeric gates (coverage, lint, performance) chosen. That is `constraint-driven-development`; this policy only requires that the chosen gates pass.

## The Process

### Step 1: Detect before you ask

Never ask what you can read:

| What | Where to look |
|------|---------------|
| Host and default branch | `git remote -v`, `git symbolic-ref refs/remotes/origin/HEAD` |
| Existing rules | `AGENTS.md`, `CLAUDE.md`, `CONTRIBUTING.md`, `.cursor/rules`, `.github/copilot-instructions.md` |
| PR template | `.github/pull_request_template.md`, `.github/PULL_REQUEST_TEMPLATE/`, `.gitlab/merge_request_templates/` |
| Ownership | `CODEOWNERS` in the root, `.github/`, or `docs/` |
| Commit format | `git log --format=%s -30 origin/<default>`; a `commit-msg` hook, commitlint config, or PR-title check; on GitHub, the squash defaults (`gh api repos/{owner}/{repo} --jq '{squash_merge_commit_title, squash_merge_commit_message}'`; `null` may mean the token can't see them) |
| Checks | `.github/workflows/`, `.gitlab-ci.yml`, git hooks, `CONSTRAINTS.md`; the check names from a recent run; whether CI also runs on pushes to the default branch |
| Protection | GitHub: `gh api repos/{owner}/{repo}/rulesets`, `.../branches/{branch}/protection` |
| Team | `git shortlog -sn` for how many humans review; whether agents push as their own account or the maintainer's |
| Merge volume | Merged PRs per day, which decides whether a merge queue is worth it |

Report what you found in two or three lines, then ask only what is left. Anything you could not read (no network, no admin rights) goes in the report as unchecked, not guessed.

### Step 2: Five questions, each with a default

Ask one at a time (the `interview-me` discipline). Lead with your guess from Step 1. Every question has a default, so "I don't know" still produces a working policy.

```
Q1: Who may merge a PR an agent opened?
    (a) The agent, after the review loop: local review rounds pass, then a reviewer in a
        fresh session comes back clean on the PR, and the merge gates hold. A human is
        asked only when the loop escalates, and for Q3 paths.
    (b) The agent, once the merge gates hold and a human approved.
    (c) A human only. Agents may mark a PR ready, never merge it.
    (d) The agent without any review for low-risk PRs only (see Risk tiers);
        one of the above for everything else.
DEFAULT if unsure: (a) when a PR reviewer in a fresh session is available (Codex on
GitHub, a review bot); (c) when nothing but a human would review.
```

```
Q2: Which reviewers, and how many local rounds before a human is asked?
    Local reviewer: a review skill or command, a reviewer agent, or a second model.
    PR reviewer: any reviewer in a fresh session; the same model that wrote the change is fine.
    Escalation: after 3 local rounds that still return blocking findings.
DEFAULT if unsure: the repo's review skill locally; on GitHub, Codex on the PR, requested by
commenting `@codex review` on every new head SHA; escalate after 3.
Why: the author session cannot review its own work. It shares the blind spots that produced
the bug. A fresh session, with only the diff and the requirements, doesn't, even when it is
the same model.
For Q1 (b) or (c), also ask how many human approvals, and whether code owners must approve owned paths.
```

```
Q3: Which paths always need a human, whatever Q1 says?
GUESS from the repo: CI config, auth, payments, migrations, infra, secrets handling,
dependency manifests, and the policy files themselves (AGENTS.md, CODEOWNERS, the template).
DEFAULT if unsure: that list.
```

```
Q4: Do several agent sessions routinely have PRs open against the same branch at once?
    (a) No, or rarely. Normal PR flow, even with more than one agent tool.
    (b) Yes. Keep one PR open at a time; finished work waits as a local branch
        and is rebased onto the new tip before it opens.
DEFAULT if unsure: (a). Switch to (b) when CI reruns after every merge start to queue.
```

```
Q5: How big may one PR be, and does it start as a draft?
DEFAULT if unsure: one concern per PR. Count only code lines: tests, docs, generated files,
and lockfiles don't count. Up to 1,000 changed code lines by default: medium, 500 to 1,000,
is the usual size for a feature, and smaller is fine.
Large, 1,000 to 1,500, needs the human's explicit approval for that PR before it opens.
Past 1,500, split it. Open as a draft; mark ready only once the raise checklist
(local checks included) holds on the pushed head; move it back to draft whenever
local work (a finding, a bug, a failing or pending local check) starts again.
Why count code only: tests and docs make a change easier to review, so a size limit that
counts them pushes agents to cut exactly the parts a reviewer needs.
```

Stop at five. The merge method defaults to squash: one reviewed PR becomes one commit on the default branch, which a revert undoes in one step. Use another method only when the human asks for it, not because history shows merge commits. Branch naming can be read from history; with none, use `<type>/<topic>`. Set the repository's merge options to match in Step 7: allow only the chosen method (squash by default), and delete the branch automatically after merge.

The commit format has a default too. Use the one the repo's written rules (or a `commit-msg` hook, commitlint config, or PR-title check) already set. With none, use conventional commits, `type(scope)!: description`, with the types in `git-workflow-and-versioning`, the scope optional, and `!` for a breaking change. Only when most of the last 30 subjects follow some other unwritten format, name it in the Step 1 report and let the user pick which one to write down, as part of that report rather than a sixth question. Either way, write the format into the policy as a rule, with the type list; don't leave it to the commit skill. A skill's format is an example, which some sessions follow and some don't, so the history mixes `feat(api): ...` with `Add ...`. Under squash merges the format covers three things, since the PR becomes the commit:

- **Commit subjects** on the branch.
- **The PR title**, which becomes the squash commit's subject. A breaking change puts `!` in the title, since the squash body (or a queue's empty body) drops any `BREAKING CHANGE:` footer from the branch commits.
- **The squash commit itself.** A direct merge sets its title (the PR title followed by ` (#<n>)`) and its body (a one-paragraph summary of what changed and why, usually the first paragraph of the PR's Summary) explicitly. Left to GitHub's defaults, a one-commit PR lands with that commit's subject instead of the PR title, and the body becomes a bullet list of every commit on the branch, so the history looks different depending on who merged and how. A merge queue takes no title or body, so its commits use the repository defaults set in Step 7 (see [references/branch-protection.md](references/branch-protection.md)).

A custom body also drops the trailers GitHub's default would carry over from the branch commits, such as `Co-authored-by` and `Signed-off-by`; if the repo requires them, the rule says to add them back.

Keep any trailer rule the repo already has, including a rule against one (such as no session links or `Co-Authored-By` lines); the summary body doesn't change it.

### Step 3: Write the policy into AGENTS.md

Add a `## Pull requests` section with **Raising**, **Reviewing**, and **Merging** parts, filled from the answers. Start from [references/agents-md-pr-section.md](references/agents-md-pr-section.md) and cut what does not apply. Keep it to rules an agent can check itself against.

`AGENTS.md` is the shared file most harnesses read. If the repo has a `CLAUDE.md`, add one line pointing at the section instead of copying it, so the two cannot drift. If neither exists, create `AGENTS.md` and a `CLAUDE.md` containing `@AGENTS.md`.

Write the commit format into the Raising part (branch commits and the PR title) and the Merging part (the squash commit's title and body, or the queue's defaults), from the template's lines.

Write each merge rule as a condition that is true or false on the PR's head commit from the host's API: "required checks green on the head commit", not "tests pass". A condition an agent cannot verify is one it will guess at.

### Step 4: Write the review loop and handoff

For Q1 (a), write the loop from [references/review-loop.md](references/review-loop.md) into the Reviewing part of the section:

- **Local rounds before push.** Each round, a fresh local reviewer reads `base...HEAD`. Every finding is first weighed (how likely it is, what happens when it does, what the fix costs the system, and whether it is one instance of a class), then classified as Fix, Decline (wrong, or too rare and minor to justify the fix, with the reasoning), Defer (valid but out of scope, including a systematic fix for a whole class, as a follow-up issue), or Needs human. Fix the Fix items and run the next round. Stop when a round has nothing to fix.
- **Escalate** to the human on any Needs human item, after three rounds that still return blocking findings, or when a fixed or declined finding comes back.
- **Local CI once**, after the last round and right before the push, with focused tests for each fix during the rounds.
- **PR review.** Push, open the PR as a draft, mark it ready once the raise checklist (local checks included) holds on the pushed head, and request the PR reviewer, in a fresh session, on the head SHA. With Codex, that is a `@codex review` comment, posted again for every new head SHA; see [references/review-loop.md](references/review-loop.md) for how to read its result. Clean means check the merge gates and merge. Findings move the PR back to draft and go back to the local rounds, and the round count carries over.
- **Keep open PRs current.** Without a merge queue, the agent working on an open PR rebases it as soon as it notices the base moved, not only at merge time. A **clean** rebase (no conflicts, every commit patch-identical in `git range-diff`, full local checks passing on the new head with no fix) keeps the PR reviewer's clean verdict; any other rebase needs a new review. The procedure is in [references/review-loop.md](references/review-loop.md).

For every option, a PR that changes `AGENTS.md` or `CLAUDE.md` also gets an **instruction-file review**: a fresh session with a rules-file skill (this pack's `context-engineering`), plus this skill when the Pull requests section changes, run after the last local round (under Q1 b, c, or d, before marking the PR ready) and listed in the raise checklist. See [references/review-loop.md](references/review-loop.md).

For every option, the review handoff needs two halves, both in [references/review-handoff.md](references/review-handoff.md):

- **Requesting.** What the reviewer gets: the base and head SHAs, the `--stat` file list, the requirements, and nothing from the author's session. A clean review over an empty diff, or over a file list that doesn't match `--stat`, counts as a failed review, not a pass.
- **Receiving.** How the author answers: check each comment against the code before changing anything, ask about every unclear item before touching any, push back with evidence, and close each thread with fix, commit, push, a reply naming the commit SHA, then resolve.

Copy the parts that fit into the Reviewing part of the AGENTS.md section.

### Step 5: Add the PR template

Write the host's template from [references/pull-request-template.md](references/pull-request-template.md). Its sections match what `prepare-pr` drafts, so an agent using that skill fills it directly. If a template exists, add only the missing sections. State in AGENTS.md that a PR missing a required section is not ready; agents follow a template they are told is enforced.

### Step 6: Add CODEOWNERS for the human-only paths

Map each Q3 path to an owner who responds. On GitHub this turns "needs a human" into a required review once the ruleset requires code owner review. Leave out paths with no real owner; an entry naming someone who never reviews blocks merges forever.

When every PR needs a human approval (Q1 b or c), also add a catch-all `*` line for the human owner. Otherwise an approval from a reviewing agent's account satisfies the approval count and no human approval is enforced. If you can't find the owner's login, write a placeholder, and say that GitHub ignores unknown owners until it is replaced. Check existing entries too: a team must be written `@org/team`, and a bare `@team` is read as a user that probably doesn't exist, so the rule was never enforced.

### Step 7: Back the merge rule with host settings

Prose stops a careful agent; host settings stop the rest. Propose the settings in [references/branch-protection.md](references/branch-protection.md) that match the answers: required checks on an up-to-date branch, approvals dismissed on new commits, approval of the most recent push by someone other than its pusher, code owner review, resolved threads, no force-push or deletion of the default branch, and merge options that match the policy's merge method (by default squash only, with `delete_branch_on_merge` on, and the squash commit's defaults set to the PR title and an empty body). No bypass for the agent's identity.

Agents need their own accounts (a GitHub App or bot), not the maintainer's token. The host won't let an author approve their own PR, so an agent PR opened as the only human can never be approved, and the agent inherits that human's admin rights. With one human maintainer, the maintainer also needs a way to merge their own PRs: a bypass for the admin role limited to pull requests, never for an agent identity.

If merge gate 4 can't be checked because CI doesn't run on pushes to the default branch, propose adding that trigger. If the CI you are about to make required can't pass as written (no checkout, no dependency install), say so first: a required check that always fails blocks every merge.

Give the reviewing agent a credential that can comment but cannot write contents, so a review cannot turn into a merge. It posts comment reviews only, with its verdict (clean, or blocking findings) in the body. Not approvals, so a human approval, where one is required, stays a human's; and not request-changes reviews, which stay blocking after the fix until someone with write access dismisses them. If agents merge (Q1 a, b, or d), the merge call carries the head SHA the gates were checked on (the reviewed head, or after a clean rebase the new head), so a later push makes the host refuse the merge, and, on a direct merge, the squash commit's title and body, so the commit follows the format whoever merges.

These settings change who can merge for everyone. Show the user the exact command and apply it only after they say yes. Without admin rights, hand them the commands. Where the host cannot enforce a rule, write the gap into the policy and name what catches it.

### Step 8: Enforce the local half with hooks

The commit format is the first rule to move out of prose. Offer a `commit-msg` hook for branch commits (`enforce-rules-with-hooks` has the recipe) and the same check in CI on the PR title, since the title becomes the squash commit's subject. Add `edited` to that workflow's `pull_request` types, alongside `opened`, `synchronize`, and `reopened` (listing types replaces the defaults), because renaming the PR changes the next commit. A git hook can't see the merge call; an agent `PreToolUse` hook can refuse a direct merge call that doesn't pass a title and body. What the summary paragraph says stays prose.

The host only sees what is pushed. Rules about what happens before the push, such as "full local CI once before push" or "no push while a review round has open Fix items", can be enforced where the agent runs. For Claude Code, a `PreToolUse` hook on `Bash` in `.claude/settings.json` can refuse a `git push` unless the local CI passed on the current `HEAD` (for example, a script that records the passing SHA and a hook that compares it), and refuse `--force` or `--no-verify` on a branch under review. Offer this for any rule the policy can't get from host settings, and prefer it to a CI job for checks about the local loop. Other harnesses have their own hook points; where none exists, the rule stays prose and goes on the gap list.

### Step 9: Verify with a throwaway PR

Open a draft PR with a trivial change, then confirm the template appears, the required checks are listed as required, a merge is refused before approval, an approval is dismissed by a new push, and a change to an owned path requests its owner. Close the PR, delete the branch, and report what held and what didn't.

## Merge gates

The Merging part of the policy lists these, adjusted to the answers. All hold on the PR's head commit at the moment of merge:

1. Every required check is green on the head commit. Pending means wait and report, not merge. Green on an older commit does not count.
2. A failed check is classified (defect, flake, infrastructure, outdated pin, or other) before anything is re-run. One re-run of a check classified as a flake, said in the PR, is fine; repeated re-runs until green are not.
3. A red check that isn't required is classified too, or shown to be red on the base branch. "Not required" decides only that it can't block, not that it can be ignored.
4. The base branch's latest run is green, so a red base isn't blamed on the PR.
5. The review Q1 requires covers this head commit: for Q1 (a), the PR reviewer came back clean on this SHA, or on an earlier head linked to it only by clean rebases; otherwise, the required approvals were given on it. No review requests changes. A change to `AGENTS.md` or `CLAUDE.md` also had its instruction-file review run after the last change to either file (a clean rebase doesn't count), clean or with every finding classified.
6. Every review thread is resolved.
7. The branch contains the base tip, or a merge queue tests the result.
8. The title follows the commit format (the PR-title check is green, where there is one) and has no WIP, DRAFT, or DO NOT MERGE marker, and the PR is not a draft.
9. Whoever merges has the authority Q1 gave. For an agent, that is the written policy or an explicit instruction for this PR; an approval from an earlier conversation does not carry over.

**Fix forward.** A red check is fixed with a new commit on the same branch. Don't amend pushed commits or force-push a branch under review, except to rebase onto the base tip, and say so in a PR comment when you do. Move the PR back to draft while a fix is in flight, and mark it ready again once the fix is pushed and the raise checklist holds on the new head.

## Risk tiers

Use this only when the user picks Q1 (d). Sort each PR as low or high risk, and let only low-risk PRs merge without a human:

- **Low:** docs, tests, styling, refactors with no behavior change, code behind a feature flag that is off, dependency patch bumps from an allowlisted bot.
- **High:** auth, payments, data integrity, security, infrastructure, migrations, anything in Q3.
- **Hard overrides beat any classifier:** a PR touching an owned path, or more than ~100 files, is high. A first-time author is never auto-approved. Deleting a test is high, and so is changing test configuration, since both can weaken the checks that make low risk safe.
- **Enforce it with a required check.** GitHub can't require two approvals on some files and none on others. Set the ruleset's approval count to 0, keep code owner review for the owned paths, and add a required status check (a "risk gate") that passes a low-risk PR and, for everything else, passes only once enough human approvals are on the head commit. Run the gate from the base branch (for example a `pull_request_target` workflow that never checks out the PR's code), so a PR can't change the rule that judges it.
- **Fail to a human.** When classification errors or is unsure, the PR goes to normal review. Tune it to over-flag; an extra review costs far less than an unreviewed risky change.
- **Roll out in stages:** classify silently, then show labels, then enforce. Name a stop condition up front, such as reverts rising above a set multiple of the current rate, and turn auto-merge off when it trips.

## Common Rationalizations

| Rationalization | Reality |
|---|---|
| "It's a small repo, we don't need rules yet" | The first agent PR sets the precedent. Five answers now are cheaper than reverting a self-merged change. |
| "The agent ran the tests, that's a review" | Tests check what they cover. Review checks what they don't. |
| "The reviewer found it, so fix it" | A correct finding about a case that almost never happens can cost more to fix than it saves. Weigh likelihood, impact, and the fix's cost first. |
| "I'll fix every instance of this in this PR" | Fix this site if it qualifies, and defer the systematic fix for the class as a follow-up that lists the sites. |
| "One more local round will settle it" | After three rounds the reviewers are usually trading preferences. Ask the human. |
| "Run the full CI after every review round to be safe" | Reviews don't change code; fixes do. Test what each fix touched, then run the full CI once before the push. |
| "The check is flaky, re-run until green" | Re-running until green turns a real intermittent defect into a merged one. Classify first. |
| "Branch protection slows us down" | It slows merges that shouldn't happen. A PR that meets the gates merges as fast as before. |
| "Let the agent merge everything and revert if needed" | Migrations, published packages, and sent messages don't revert. Q3 exists for them. |
| "Put the policy in CLAUDE.md only" | Other harnesses don't read it. AGENTS.md is the shared file; CLAUDE.md points to it. |

## Red Flags

- A PR approved by the same session or account that authored it
- A merge on checks that are pending, skipped, or green only on an older commit
- A red check re-run without a classification, or a check made non-required to get a merge through
- A clean review whose file list doesn't match the PR's diff
- A review carried over a rebase that had conflicts, or whose range-diff shows a changed commit
- An agent merge with no PR-reviewer verdict on the merged SHA or on an earlier head linked to it only by clean rebases, or a PR body with no record of the local rounds
- A policy that says "tests pass" with no named required check behind it
- A commit format that appears only as an example, or a direct squash merge that leaves the title and body to the host's defaults
- AGENTS.md and CLAUDE.md holding two copies of the PR rules
- The agent's identity on the ruleset's bypass list, or branch protection changed without the user's yes

## Verification

- [ ] `AGENTS.md` has a Pull requests section with Raising, Reviewing, and Merging rules
- [ ] The commit format is written as a rule, covering branch commits, the PR title, and the squash commit's title and body (or the queue's defaults)
- [ ] Every merge gate is checkable on the head commit from the host's API
- [ ] The review section names the reviewers, the finding categories, the escalation point, and what the reviewer gets
- [ ] The policy says who rebases open PRs when the base moves, and when a review carries over a rebase
- [ ] `CLAUDE.md`, if present, points to the section instead of copying it
- [ ] A PR template exists and matches the raise checklist
- [ ] Human-only paths are in CODEOWNERS with owners who respond
- [ ] Host settings match the policy, applied only with the user's approval, or each gap is written down
- [ ] A throwaway PR confirmed the template, required checks, blocked merge, and dismissed approval
