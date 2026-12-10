# AGENTS.md: Pull requests section template

Copy the section below into `AGENTS.md`, fill the bracketed parts from the answers, and delete lines that do not apply. Keep every merge rule checkable on the PR's head commit.

```markdown
## Pull requests

These rules apply to every PR, whoever or whatever opens it.

### Raising

- Branch from `[default branch]`. Name it `[type]/[short-topic]`.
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
  - [ ] Anything not verified is named in the body, with the reason.
  - [ ] No unrelated changes (formatting, renames, drive-by fixes) in the diff.
- Never push to a branch you did not open unless its author asked.

### Reviewing

- [Review loop, Q1 a] Before pushing, run local review rounds with [local reviewer]. Each round reviews `base...HEAD` in a fresh context. Weigh every finding first: how likely the case is, what happens when it occurs, what the fix costs the system (complexity, risk, new state), and whether it is one instance of a class. Then classify it as **Fix** (correct, in scope), **Decline** (wrong, or rare and low impact with a fix that costs more than the failure; reply with the evidence or the weighing), **Defer** (valid, out of scope, or a systematic fix for a whole class; open a follow-up issue listing the sites), or **Needs human** (a product or design choice, a conflict with a user decision, or a finding that comes back after it was fixed or declined). Fix the Fix items and run the next round. Stop when a round has nothing to fix.
- Ask the human, with the open items and their history, on any Needs human item or after [3] rounds that still return blocking findings. Rounds count across the whole PR.
- During rounds, run the tests each fix touched. Run the full local CI (`[ci command]`) once, after the last round and right before the push.
- After pushing, request [PR reviewer] on the head SHA, in a fresh session with no memory of the authoring session; it may be the same model that wrote the change. On GitHub the default is Codex: comment `@codex review` on the PR, and post it again for every new head SHA, except after a clean rebase (see Keeping open PRs current).
- Reading Codex's result: a reply saying "Didn't find any major issues" on the current head SHA, or on an earlier head linked to it only by clean rebases, with no new inline comments, is clean. If the reply names no commit, it counts only when it came after the latest `@codex review` and nothing was pushed since. Each inline comment is a finding; take it back to the local rounds, fix forward, reply on its thread with the fixing commit SHA, resolve it, and post `@codex review` again. Any other outcome (a reply asking for an environment, a usage-limit or error reply, or no reply) means no review ran; don't merge on it.
- Record the rounds, and every declined or deferred finding with its reason, in the PR body.
- [Otherwise] Every PR needs [one human approval | an independent agent review and one human approval | code owner approval on owned paths] before merge.
- The session or account that authored a PR does not review or approve it.
- A reviewing agent gets the base and head SHAs, the `--stat` file list, and the requirements, not the author's session. It stays read-only and reports findings as blocking or non-blocking with `file:line`. It posts comment reviews only, never approvals or request-changes reviews, and states its verdict (clean, or blocking findings) in the review or comment body. A request-changes review would stay blocking until someone dismisses it, even after the fix.
- A clean review whose file list doesn't match the PR's diff is a failed review. Run it again.
- An approval covers its head commit. New commits need a fresh review of those commits; after a rebase, review the whole range again, unless the rebase was clean (see Keeping open PRs current).
- **Agent instruction files.** A PR that changes `AGENTS.md` or `CLAUDE.md` also gets an instruction-file review before it merges: a fresh session over the change with [a rules-file skill, e.g. `context-engineering`], plus `pr-review-and-merge-policy` when the change touches this section. Take its findings through the local rounds like any other, and record the skills used, the verdict, and the head SHA it covered in the PR body. It carries over after a clean rebase, like the PR review.
- Answering review: ask about every unclear comment before changing anything; check each comment against the code; push back with evidence when it is wrong. Close each thread with fix, commit, push, a reply naming the commit SHA, then resolve.
- Owned paths need their CODEOWNERS owner: [CI config, auth, migrations, infra, dependency manifests, AGENTS.md, CODEOWNERS, the PR template].

### Merging

A PR merges only when all of these are true on its head commit:

- [ ] Every required check is green on the head commit. Pending means wait.
- [ ] Any failed or red non-required check was classified (defect, flake, infrastructure, outdated pin, other) before a re-run, and the classification is in the PR.
- [ ] `[default branch]` is green, so a red base isn't blamed on this PR.
- [ ] [Review loop] [PR reviewer] came back clean on this head SHA, or on an earlier head linked to it only by clean rebases. [Otherwise] Required approvals were given on this commit. Either way, no review requests changes.
- [ ] Every review thread is resolved.
- [ ] The branch contains the `[default branch]` tip.
- [ ] Not a draft, and the title has no WIP or DO NOT MERGE marker.
- [ ] A change to `AGENTS.md` or `CLAUDE.md` had the instruction-file review come back clean, or its findings closed through the local rounds, on this head or one linked to it only by clean rebases.

Who merges: [the authoring agent once the above holds; a human approves owned paths first | the authoring agent once the above holds and a human approved | a human only | the authoring agent for low-risk PRs, a human for everything else].
An agent merges only under this policy or an explicit instruction for this PR. An approval from an earlier conversation does not carry over. Merge pinned to the head the conditions above were checked on (after a clean rebase, the new head, not the one the reviewer saw), so a later push makes the merge fail.

**Keeping open PRs current.** Whenever `[default branch]` gets a new commit, every open PR whose branch no longer contains its tip is rebased by the agent that authored it, promptly, not only at merge time:

1. Move the PR to draft.
2. Record the old head (`git rev-parse HEAD`), run `git fetch origin`, rebase onto `origin/[default branch]`, then run the full local checks.
3. Push with `git push --force-with-lease`, and note the rebase in a PR comment.
4. Mark the PR ready once the raise checklist holds on the new head, then request [PR reviewer] for the new head SHA, unless the rebase was clean.

A rebase is clean when it had no conflicts, `git range-diff origin/[default branch] <old-head> HEAD` shows every commit patch-identical (`=`), and the full local checks pass on the new head. Then the clean review of the old head carries over to the new one. Post the range-diff output and the check results in the rebase comment. Required checks still have to be green on the new head. A conflict that needs a product or design choice is Needs human.

Fix red checks forward: a new commit on the same branch, with the PR back in draft until the fix is pushed and the raise checklist holds again on the new head. Don't amend pushed commits or force-push a branch under review, except to rebase onto `[default branch]`, and note the rebase in a PR comment. Never skip, disable, or quarantine a test to get green.

Merge method: [squash, the default; another method only if the human asked for it]. Delete the branch after merge.
```

For an existing `CLAUDE.md`, add only:

```markdown
Follow the Pull requests section of AGENTS.md for raising, reviewing, and merging PRs.
```

If the repo has no `CLAUDE.md`, create it with the single line `@AGENTS.md`.
