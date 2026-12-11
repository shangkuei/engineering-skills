# AGENTS.md: Pull requests section template

Copy the section below into `AGENTS.md`, fill the bracketed parts from the answers, and delete lines that do not apply. Keep every merge rule checkable on the PR's head commit.

```markdown
## Pull requests

These rules apply to every PR, whoever or whatever opens it.

### Raising

- Branch from `[default branch]`. Name it `[type]/[short-topic]`.
- Commit subjects and the PR title use `[type(scope)!: description]`, with one of these types: `[feat, fix, docs, chore, refactor, test, perf, build, ci, style, revert]`. The scope is optional; `!` (or a `BREAKING CHANGE:` footer) marks a breaking change. [Squash] The PR title becomes the squash commit's subject on `[default branch]`, so it follows the format too, and a breaking PR's title carries `!`: the squash body replaces the branch commits, so their footers don't reach `[default branch]`.
- One concern per PR. Size counts changed code lines only; tests, docs, generated files, and lockfiles don't count.
  - Up to [1,000] code lines by default. Medium, [500-1,000], is the usual size for a feature; smaller is fine.
  - Large, [1,000-1,500] code lines: only with the maintainer's explicit approval for this PR, asked before it opens. Say in the body that it was approved.
  - Over [1,500]: split into sequential PRs.
- [Parallel agents only] Keep one PR open at a time. Finished work waits as a committed local branch; when the open PR merges, rebase the next branch onto the new tip, then push and open it.
- Open as a draft. The draft state then tracks the local work, in both directions:
  - **Ready** only once all of the items below hold on the pushed head.
  - **Back to draft** as soon as local work starts again: a review finding to weigh or fix, a bug, a red or pending local check. It stays a draft until the items below hold again on the pushed head.

  Raise checklist:
  - [ ] Local checks pass: `[test command]`, `[lint command]`. Don't push a commit you know fails locally.
  - [ ] The body fills every section of `.github/pull_request_template.md`. A PR missing a section is not ready.
  - [ ] When `AGENTS.md` or `CLAUDE.md` changed: the instruction-file review ran after the last change to either file (a clean rebase doesn't count) and is recorded in the body.
  - [ ] Anything not verified is named in the body, with the reason.
  - [ ] No unrelated changes (formatting, renames, drive-by fixes) in the diff.
- Never push to a branch you did not open unless its author asked.

### Reviewing

- [Review loop, Q1 a] Before pushing, run local review rounds with [local reviewer]. Each round reviews `base...HEAD` in a fresh context. Weigh every finding first: how likely the case is, what happens when it occurs, what the fix costs the system (complexity, risk, new state), and whether it is one instance of a class. Then classify it as **Fix** (correct, in scope), **Decline** (wrong, or rare and low impact with a fix that costs more than the failure; reply with the evidence or the weighing), **Defer** (valid, out of scope, or a systematic fix for a whole class; open a follow-up issue listing the sites), or **Needs human** (a product or design choice, a conflict with a user decision, or a finding that comes back after it was fixed or declined). Fix the Fix items and run the next round. Stop when a round has nothing to fix.
- Ask the human, with the open items and their history, on any Needs human item or after [3] rounds that still return blocking findings. Rounds count across the whole PR.
- During rounds, run the tests each fix touched. Run the full local CI (`[ci command]`) once, after the last round and right before the push.
- After pushing, request [PR reviewer] on the head SHA, in a fresh session with no memory of the authoring session; it may be the same model that wrote the change. On GitHub the default is Codex: comment `@codex review` on the PR, and post it again for every new head SHA, except after a clean rebase of a head Codex found clean (see Keeping open PRs current).
- Reading Codex's result: a reply saying "Didn't find any major issues" on the current head SHA, or on an earlier head linked to it only by clean rebases, with no new inline comments, is clean. If the reply names no commit, it counts only when it came after the latest `@codex review` and nothing was pushed since. Each inline comment is a finding; take it back to the local rounds, fix forward, reply on its thread with the fixing commit SHA, resolve it, and post `@codex review` again. Any other outcome (a reply asking for an environment, a usage-limit or error reply, or no reply) means no review ran; don't merge on it.
- Record the rounds, and every declined or deferred finding with its reason, in the PR body.
- [Otherwise] Every PR needs [one human approval | an independent agent review and one human approval | code owner approval on owned paths] before merge.
- The session or account that authored a PR does not review or approve it.
- A reviewing agent gets the base and head SHAs, the `--stat` file list, and the requirements, not the author's session. It stays read-only and reports findings as blocking or non-blocking with `file:line`. It posts comment reviews only, never approvals or request-changes reviews, and states its verdict (clean, or blocking findings) in the review or comment body. A request-changes review would stay blocking until someone dismisses it, even after the fix.
- A clean review whose file list doesn't match the PR's diff is a failed review. Run it again.
- An approval covers its head commit. New commits need a fresh review of those commits; after a rebase, review the whole range again. [Review loop] The exception is the PR reviewer's clean verdict, which carries over a clean rebase (see Keeping open PRs current); human approvals never carry over.
- **Agent instruction files.** A PR that changes `AGENTS.md` or `CLAUDE.md` also gets an instruction-file review, [Review loop] after the last local round and before the full local checks [Q1 b, c, d: before marking the PR ready]: a fresh session over the change, with the review handoff above, using [a rules-file skill, e.g. `context-engineering`], plus `pr-review-and-merge-policy` when the change touches this section. A Fix it returns goes through a new local round, which counts toward the round limit. Record the skills used, the verdict, and the head SHA it covered in the PR body. Run it again when a fix, or a rebase that wasn't clean, changes either file. If it can't run, name it under Not verified, tell the maintainer, and don't mark the PR ready.
- Answering review: ask about every unclear comment before changing anything; check each comment against the code; push back with evidence when it is wrong. Close each thread with fix, commit, push, a reply naming the commit SHA, then resolve.
- Owned paths need their CODEOWNERS owner: [CI config, auth, migrations, infra, dependency manifests, AGENTS.md, CODEOWNERS, the PR template].

### Merging

A PR merges only when all of these are true on its head commit:

- [ ] Every required check is green on the head commit. Pending means wait.
- [ ] Any failed or red non-required check was classified (defect, flake, infrastructure, outdated pin, other) before a re-run, and the classification is in the PR.
- [ ] `[default branch]` is green, so a red base isn't blamed on this PR.
- [ ] [Review loop] [PR reviewer] came back clean on this head SHA, or on an earlier head linked to it only by clean rebases. [Otherwise] Required approvals were given on this commit. Either way, no review requests changes.
- [ ] Every review thread is resolved.
- [ ] The branch contains the `[default branch]` tip (`git merge-base --is-ancestor origin/[default branch] origin/<branch>` after a fetch, with `origin/<branch>` at the PR's head SHA), or a merge queue tests the result.
- [ ] Not a draft, and the title follows the commit format ([the PR-title check is green]) and has no WIP or DO NOT MERGE marker.
- [ ] A change to `AGENTS.md` or `CLAUDE.md` had its instruction-file review run after the last change to either file, a clean rebase not counting as a change, and it came back clean or every finding was classified in the local rounds.

Who merges: [the authoring agent once the above holds; a human approves owned paths first | the authoring agent once the above holds and a human approved | a human only | the authoring agent for low-risk PRs, a human for everything else].
An agent merges only under this policy or an explicit instruction for this PR. An approval from an earlier conversation does not carry over. Merge pinned to the head the conditions above were checked on (after a clean rebase, the new head, not the one the reviewer saw), so a later push makes the merge fail.

**Keeping open PRs current.** [Review loop, no merge queue] Every merge moves `[default branch]` and leaves the other open PRs behind it. The agent working on an open PR checks that its branch still contains the tip (`git fetch origin && git merge-base --is-ancestor origin/[default branch] HEAD`) when a session starts work on the PR, after another PR merges during the session, and before checking the merge gates. If it doesn't, rebase right away, not only at merge time:

1. Move the PR to draft.
2. Record the PR's pushed head as the old head: `git rev-parse origin/<branch>`. Local `HEAD` must equal it, so push or drop unpushed commits first. Rebase onto `origin/[default branch]`, then run the full local checks.
3. If a check fails, that is a Fix item: take it through the local rounds and commit the fix on top of the rebase.
4. Push once, whether or not there was a fix, with `git push --force-with-lease=<branch>:<old-head>`, so a push made since you recorded the old head is not overwritten.
5. Comment on the PR with the old and new head SHAs, the range-diff output, and the local check results.
6. Mark the PR ready once the raise checklist holds on the new head.
7. Request [PR reviewer] for the new head SHA, unless the rebase was clean and the old head had its clean verdict (directly or through earlier clean rebases).

A rebase is clean when it had no conflicts, `git range-diff origin/[default branch] <old-head> HEAD` shows every commit patch-identical (`=`), and the full local checks pass on the new head with no fix. Then [PR reviewer]'s clean verdict on the old head carries over to the new one. A head is linked to the reviewed one only by clean rebases when every rebase since has a rebase comment showing an all-`=` range-diff and passing checks. Required checks still have to be green on the new head. A conflict that needs a product or design choice is Needs human.

[Approvals, no merge queue] Rebase onto `[default branch]` when the PR is otherwise ready to merge, not on every new base commit: the host dismisses approvals on the rebase push, so the PR needs fresh approvals on the new head.

Fix red checks forward: a new commit on the same branch, with the PR back in draft until the fix is pushed and the raise checklist holds again on the new head. Don't amend pushed commits or force-push a branch under review, except to rebase onto `[default branch]`, and note the rebase in a PR comment. Never skip, disable, or quarantine a test to get green.

Merge method: [squash, the default; another method only if the human asked for it]. Delete the branch after merge.

[Squash, no merge queue] The merge sets the squash commit's title and body; don't leave them to the host's defaults. The title is the PR title followed by ` (#<n>)`. The body is one paragraph that says what changed and why, usually the first paragraph of the PR's Summary, not the list of branch commits. [Trailers: the repo's rule, e.g. "No session links or other trailers in the body." or "Add the `Signed-off-by` and co-author lines from the branch commits; a custom body drops them."] On GitHub, read the title from the PR and pass the paragraph from a file, since Markdown backticks inside a double-quoted shell argument run as commands:

~~~bash
title=$(gh api repos/[owner]/[repo]/pulls/<n> --jq .title)
gh api -X PUT repos/[owner]/[repo]/pulls/<n>/merge -f sha=<head-sha> -f merge_method=squash \
  -f commit_title="$title (#<n>)" -F commit_message=@<file>
~~~

[Squash, merge queue] Queued squash commits take the repository's squash defaults: [with `PR_TITLE` and `BLANK` set, the PR title and an empty body | the settings actually in place]. The PR title is the whole record, so it carries the change.
```

For an existing `CLAUDE.md`, add only:

```markdown
Follow the Pull requests section of AGENTS.md for raising, reviewing, and merging PRs.
```

If the repo has no `CLAUDE.md`, create it with the single line `@AGENTS.md`.
