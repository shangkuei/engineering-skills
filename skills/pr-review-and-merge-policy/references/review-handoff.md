# Review handoff

How a PR is handed to a reviewer, and how its author answers the review. Copy the parts that fit into the Reviewing part of the AGENTS.md section.

## Requesting a review

The reviewer judges the work, not the author's reasoning, so it gets the change and the requirements and nothing from the author's session.

Give the reviewer:

- The base and head SHAs, and the range to read: `git diff <base>...<head>`.
- The `git diff --stat <base>...<head>` file list, so its report can be checked against it.
- What was built, in a sentence or two, and the requirements or plan it should meet.
- The instruction to stay read-only: no edits, no commits, no checkout that moves `HEAD` in the author's working copy. If it needs another revision, it uses a separate worktree.
- The output shape: findings as blocking or non-blocking (or Critical, Important, Minor), each with `file:line`, then a verdict.
- A list of anything it considered and set aside as out of scope, one line each with the reason, so nothing is dropped silently.

Add a security pass when the diff touches CI workflows, repository settings, shell scripts, secrets or tokens, or auth or signing code.

A reviewer does its own review. It does not spawn further reviewers.

**Check the review covered the change.** A clean result over an empty diff, or over a file list that doesn't match the `--stat`, is a failed review, not a pass. This happens when a reviewer runs in the wrong working copy or resolves a PR number against the wrong repository. Run it again from a copy that holds the branch.

**A review covers its head SHA.** Record the SHA it reviewed. If new commits land, review those commits; after a rebase, review the whole range again, unless the rebase was clean (no conflicts, every commit patch-identical in `git range-diff`, local checks passing; see [review-loop.md](review-loop.md)).

## Receiving a review

For each comment, in this order:

1. Read all comments before changing anything.
2. If any comment is unclear, ask about every unclear one before implementing any. Comments are often related, and half an understanding produces a wrong fix.
3. Check each comment against the code. Is it correct for this codebase? Does the reviewer have the context? Would it break something that works?
4. If it is wrong, push back with evidence: the code, a test, or a run that shows the behavior. If it conflicts with a decision the user made, ask the user.
5. If it suggests building something "properly", check the thing is used before building more of it.
6. Fix blocking items first, then simple ones, then larger ones, testing each.
7. Close each thread with: fix, commit, push, a reply naming the full commit SHA that fixes it, then resolve the thread. An acknowledgment without a commit, or an unrelated commit, is not a fix.

Reply with what changed, not with thanks or agreement. The commit shows the comment was heard.
