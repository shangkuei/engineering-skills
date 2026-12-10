# Review loop: local rounds, then a PR review, then merge

The default workflow for repositories where the agent may merge its own PR once reviews come back clean. Review happens in two places: repeated local rounds before anything is pushed, and one review on the PR by a reviewer in a fresh session. A human is asked only when the loop can't settle something on its own.

```
      ┌─────────────── local rounds (no push) ───────────────┐
      │ review ─► classify ─► fix ─► next round              │
      │   stop when a round has nothing to fix               │
      │   ask the human after 3 rounds, or on Needs human    │
      └──────────────────────────────────────────────────────┘
                              │
                 local CI once ─► push ─► open PR
                              │
                    PR reviewer (fresh session)
                     │                        │
                   clean                  findings
                     │                        │
           merge gates ─► agent merges   back to local rounds
```

## Reviewers

Name them in AGENTS.md so every session uses the same ones.

- **Local reviewer.** Whatever the repo names: a review skill or command (for example `/code-review` or this pack's `review`), a reviewer agent, or a second model. Each round runs in a fresh context with the review handoff in [review-handoff.md](review-handoff.md): the base and head SHAs, the `--stat`, and the requirements, nothing from the author's session.
- **PR reviewer.** Any reviewer running in a fresh session with no memory of the authoring session or the local rounds, run on the PR's head SHA. It may be the same model or tool that wrote the change: what removes the author's blind spots is the fresh context, not a different vendor. On GitHub the default is Codex, which starts a new session for each request; see "Codex as the PR reviewer" below.

## Weighing findings

A finding being correct doesn't make it worth fixing in this PR. Before you classify one, weigh it and write the answers next to it:

- **How likely is it?** Name the input, state, or timing that triggers it, and whether that happens in normal use, under load, only with corrupt data, or practically never.
- **What happens when it does?** Data loss, a security hole, or a wrong result a user acts on, versus a log line, a retry, or a confusing message.
- **What does the fix cost the system?** A guard in one place, versus new state, a new dependency, a changed interface, or extra branches every reader now has to follow. A fix that adds more risk or complexity than the failure it prevents makes the system worse.
- **Is it one instance of a class?** If the same shape exists elsewhere (every handler that reads this field, every caller of this helper), patching only the reported site leaves the rest. Count the other sites.

Then decide:

- High impact, or likely: **Fix**, whatever the cost.
- Rare and low impact, with a fix that adds real complexity: **Decline** with the reasoning ("needs X and Y at once; worst case is a retried request; the guard adds a lock to the hot path"), or **Defer** if it should be tracked.
- One instance of a class: fix this site if it qualifies on its own, and **Defer** a systematic fix that covers every site (a shared helper, a type that makes the bad state unrepresentable, a lint rule, or a check), as a follow-up issue that lists the sites found. Don't widen this PR to fix the whole class.

## Classifying findings

Sort every finding from every round into exactly one category, and record the category and the weighing next to it:

| Category | Means | Action |
|---|---|---|
| **Fix** | Correct and in scope | Fix it in this round |
| **Decline** | Wrong for this codebase, checked against the code; or correct but rare and low impact, with a fix that costs more than the failure | Reply with the evidence or the weighing; no change |
| **Defer** | Correct but outside this PR's scope, including a systematic fix for a class of issues | Open a follow-up issue and link it; for a class, list the sites and the proposed systematic fix |
| **Needs human** | A product or design choice, a conflict with something the user decided, a risk trade-off, or a finding declined once that comes back again | Stop and ask; don't guess |

Within **Fix**, keep the reviewer's severity (blocking, should fix, nit) so the PR can say what was fixed and what was only polish. A nit may be declined without evidence; anything else may not.

## Local rounds

1. Commit the work, then request a review of `base...HEAD`.
2. Classify each finding. Fix the **Fix** items, one commit per round, testing the parts the fix touched.
3. Request the next round on the new commits, and have it confirm the earlier fixes.
4. **Exit** when a round returns no **Fix** items, with nothing left in **Needs human**.
5. **Escalate** to the human, with the open items and the history of each, when:
   - anything lands in **Needs human**, or
   - three rounds have run and a round still returns blocking **Fix** items, or
   - the same finding comes back after it was fixed or declined.

   Two or three rounds is the right cap: past that, the loop is usually oscillating between two reviewers' preferences, not converging.

The rounds count across the whole PR, including rounds triggered by the PR reviewer, so the loop can't run forever by bouncing between the two.

## Local CI once, before push

Reviews are read-only, so running the full local CI after every round repeats work. Run focused tests for what each fix touched during the rounds, then the full local CI once after the last round, immediately before the push. If it fails, the fix is a **Fix** item and goes through one more round.

## The PR

1. Push and open the PR as a draft, with the template filled. In **Evidence**, list the rounds run, and the findings declined or deferred with their reasons. Mark it ready once the raise checklist (local checks included) holds on the pushed head.
2. Request the PR reviewer on the head SHA.
3. **Clean** (no blocking or should-fix findings): check the merge gates, then the agent merges pinned to the head they were checked on (the reviewed head, or after a clean rebase the new head). Nits from the PR reviewer can go to a follow-up instead, except with Codex, where the stricter rule below applies.
4. **Findings**: move the PR back to draft, take them back to the local rounds, and classify them like any other. Once a round has no Fix items left: if there are fixes, run the local checks once and push them. Mark the PR ready again once the raise checklist holds on the pushed head, then request the PR reviewer again on that head SHA.

Human-only paths (Q3) still need a human approval before merge, whatever the reviews say.

## Codex as the PR reviewer

The default PR reviewer on GitHub, when the Codex GitHub integration is installed on the repository.

- **Request it** by commenting `@codex review` on the PR, and post it again for every new head SHA, except after a clean rebase of a head Codex found clean (see below): a review covers only the commit it was run on. Don't rely on automatic reviews (on opening or marking ready); they depend on the repository's Codex settings. Skip the comment only if Codex is already reviewing this exact head.
- **Match the verdict to the head.** Codex reacts with 👀 while it works, and its reply usually names the reviewed commit ("Reviewed commit: `abc1234`"). Compare that with the PR's current head SHA, or with the head before a chain of clean rebases (see below). If the reply names no commit, it counts for the head only when it came after the latest `@codex review` and nothing was pushed since that request, so it never carries over a rebase.
- **Clean:** a reply saying "Didn't find any major issues" on the current head SHA, or on an earlier head linked to it only by clean rebases (see below), with no new inline comments. With Codex, every inline comment counts against clean, nits included.
- **Findings:** each inline review comment is one finding, tagged with a priority badge (P0 to P3). They go back to the local rounds and are weighed and classified like any other. Fix forward, reply on each thread with the fixing commit SHA, resolve it, then post `@codex review` again on the new head.
- **No review:** any other outcome (a reply asking to set up an environment, a usage-limit or error reply, or no reply) means no review ran. That isn't clean. Tell the human what Codex said and don't merge on it.

## Keeping open PRs current

This applies to the review loop (Q1 a) when no merge queue is in use; a merge queue tests each PR against the new base itself.

With squash merges, every merge to the base branch leaves the other open PRs behind its tip. Rebasing them only at merge time finds conflicts late, after the review was spent on a base that no longer exists. So the agent working on an open PR checks that its branch still contains the base tip (`git fetch origin && git merge-base --is-ancestor origin/<base> HEAD`) when a session starts work on the PR, after another PR merges during the session, and before checking the merge gates. If it doesn't, it rebases right away:

1. Move the PR to draft.
2. Record the PR's pushed head as the old head: `git rev-parse origin/<branch>`. Local `HEAD` must equal it, so push or drop unpushed commits first; otherwise the carry-over below would cover commits the reviewer never saw. Rebase onto `origin/<base>`, then run the full local checks.
3. If a check fails, that is a Fix item: take it through the local rounds and commit the fix on top of the rebase.
4. Push once, whether or not there was a fix, with `git push --force-with-lease=<branch>:<old-head>`. A bare `--force-with-lease` after a fetch compares against the value just fetched, so it protects nothing.
5. Comment on the PR with the old and new head SHAs, the range-diff output, and the local check results.
6. Mark the PR ready once the raise checklist holds on the new head.
7. Request the PR reviewer on the new head SHA, unless the rebase was clean and the old head had the reviewer's clean verdict (directly or through earlier clean rebases).

A rebase is **clean** when all of these hold:

- It had no conflicts.
- `git range-diff origin/<base> <old-head> HEAD` shows every commit as patch-identical (`=`). This works because the base branch is never rewritten, so the old base is an ancestor of the new tip and the range-diff compares only the PR's own commits.
- The full local checks pass on the new head with no fix.

After a clean rebase, the PR reviewer's clean verdict on the old head carries over to the new one, and so does the instruction-file review below. A head is linked to the reviewed one only by clean rebases when every rebase since has a rebase comment showing an all-`=` range-diff and passing checks. Anything else (a conflict, a changed commit, a fix, or no clean verdict on the old head) needs the PR reviewer again. Required CI still has to be green on the new head: a patch-identical rebase can still meet a semantic conflict with what landed on the base, and the checks are what catch it.

A conflict the author can't resolve without a product or design choice is a Needs human item. The cost is accepted: each merge re-runs CI on the other open PRs, and a PR review whenever a rebase isn't clean.

Prompt rebasing relies on an agent noticing that the base moved; the "contains the base tip" merge gate is the backstop. Write that into the policy's gaps.

With Q4 (b), only one PR is open at a time, so this applies to that PR; the next local branch is rebased before it opens, as Q4 (b) already says.

Human approvals never carry over, under any Q1 option: the host dismisses them on the rebase push. Where a PR needs one, rebase when it is otherwise ready to merge, not on every base commit.

## Instruction-file review

`AGENTS.md` and `CLAUDE.md` steer every later session, and a code reviewer reads them as prose, not as instructions an agent must follow. So under every Q1 option, a PR that changes either file also gets an instruction-file review:

- **When:** after the last local round, before the full local checks. A Fix it returns goes through a new local round, which counts toward the same round limit. Under Q1 (b), (c), or (d), with no local rounds, run it before marking the PR ready.
- **What:** a fresh session over the change, with the review handoff in [review-handoff.md](review-handoff.md), using a skill for rules files (this pack's `context-engineering`), plus this skill when the change touches the Pull requests section.
- **Record:** the skills used, the verdict, and the head SHA it covered under Evidence. Put it in the raise checklist, so the PR isn't marked ready without it.
- **Run it again** when a fix, or a rebase that wasn't clean, changes either file. Other commits and clean rebases leave it standing; the merge gate asks that it ran after the last change to either file, a clean rebase not counting as a change.
- **Unavailable:** name it under Not verified, tell the human, and don't mark the PR ready.

## What the host can enforce

The host can require the checks and block merges on stale state, but it can't see the local rounds. What keeps them honest is the PR body: the rounds, the classifications, and the declined findings are written there, where the human can spot-check them after the fact. If a PR reviewer bot posts a check or a review state the host can read, make it a required check so the merge waits for it.
