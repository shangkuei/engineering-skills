# Review loop: local rounds, then a PR review, then merge

The default workflow for repositories where the agent may merge its own PR once reviews come back clean. Review happens in two places: repeated local rounds before anything is pushed, and one review by a different reviewer on the PR. A human is asked only when the loop can't settle something on its own.

```
      ┌─────────────── local rounds (no push) ───────────────┐
      │ review ─► classify ─► fix ─► next round              │
      │   stop when a round has nothing to fix               │
      │   ask the human after 3 rounds, or on Needs human    │
      └──────────────────────────────────────────────────────┘
                              │
                 local CI once ─► push ─► open PR
                              │
                    PR reviewer (a different one)
                     │                        │
                   clean                  findings
                     │                        │
           merge gates ─► agent merges   back to local rounds
```

## Reviewers

Name them in AGENTS.md so every session uses the same ones.

- **Local reviewer.** Whatever the repo names: a review skill or command (for example `/code-review` or this pack's `review`), a reviewer agent, or a second model. Each round runs in a fresh context with the review handoff in [review-handoff.md](review-handoff.md): the base and head SHAs, the `--stat`, and the requirements, nothing from the author's session.
- **PR reviewer.** A different reviewer from the local one, ideally a different model or tool (for example Codex review, or a review bot), run on the PR's head SHA. Its value is that it doesn't share the local reviewer's blind spots, so don't swap it for another run of the local one.

## Classifying findings

Sort every finding from every round into exactly one category, and record the category next to it:

| Category | Means | Action |
|---|---|---|
| **Fix** | Correct and in scope | Fix it in this round |
| **Decline** | Wrong for this codebase, checked against the code | Reply with the evidence (code, test, or run); no change |
| **Defer** | Correct but outside this PR's scope | Open a follow-up issue and link it; no change here |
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

1. Push and open the PR with the template filled. In **Evidence**, list the rounds run, and the findings declined or deferred with their reasons.
2. Request the PR reviewer on the head SHA.
3. **Clean** (no blocking or should-fix findings): check the merge gates, then the agent merges with the reviewed head SHA. Nits from the PR reviewer can go to a follow-up instead.
4. **Findings**: take them back to the local rounds and classify them like any other. Push the fixes, then request the PR reviewer again on the new head SHA.

Human-only paths (Q3) still need a human approval before merge, whatever the reviews say.

## What the host can enforce

The host can require the checks and block merges on stale state, but it can't see the local rounds. What keeps them honest is the PR body: the rounds, the classifications, and the declined findings are written there, where the human can spot-check them after the fact. If a PR reviewer bot posts a check or a review state the host can read, make it a required check so the merge waits for it.
