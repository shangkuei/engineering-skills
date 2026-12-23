# Backing the merge rule with host settings

Apply any of these only after the user approves the exact change. They affect everyone who merges in the repository.

## GitHub: repository ruleset

Fill the check names from a recent run (`gh api repos/{owner}/{repo}/commits/{sha}/check-runs --jq '.check_runs[].name'`). A required check whose name matches nothing blocks every merge.

```bash
gh api -X POST repos/{owner}/{repo}/rulesets --input - <<'JSON'
{
  "name": "default-branch PR policy",
  "target": "branch",
  "enforcement": "active",
  "conditions": { "ref_name": { "include": ["~DEFAULT_BRANCH"], "exclude": [] } },
  "rules": [
    { "type": "deletion" },
    { "type": "non_fast_forward" },
    { "type": "pull_request",
      "parameters": {
        "required_approving_review_count": 1,
        "dismiss_stale_reviews_on_push": true,
        "require_code_owner_review": true,
        "require_last_push_approval": true,
        "required_review_thread_resolution": true,
        "allowed_merge_methods": ["squash"]
      } },
    { "type": "required_status_checks",
      "parameters": {
        "strict_required_status_checks_policy": true,
        "required_status_checks": [ { "context": "test" }, { "context": "lint" } ]
      } }
  ]
}
JSON
```

For the review-loop policy (Q1 a), and for the no-review low-risk path of Q1 (d), set `required_approving_review_count` to `0` and `require_last_push_approval` to `false`, and keep `require_code_owner_review` with CODEOWNERS listing only the Q3 paths, so those still need a human while everything else merges on checks and the PR reviewer's verdict. `require_last_push_approval` on its own demands an approval from someone other than the last pusher, so leaving it on blocks every PR when the reviewer only comments. If the PR reviewer reports a check run or commit status, add it to `required_status_checks` so the merge waits for it. Confirm on the throwaway PR that an owned path still blocks without a human approval.

| Policy rule | Setting |
|---|---|
| Approvals expire on push | `dismiss_stale_reviews_on_push` |
| The last pusher cannot be the only approver | `require_last_push_approval` |
| Human-only paths | `require_code_owner_review` plus CODEOWNERS |
| Green on the head commit, branch up to date | `required_status_checks` with `strict_required_status_checks_policy` |
| No unresolved threads | `required_review_thread_resolution` |
| No rewriting the default branch | `non_fast_forward`, `deletion` |
| Squash merge only (the default method) | `allowed_merge_methods: ["squash"]` plus the repository merge options |

Leave the bypass list empty for agent identities. With one human maintainer, add the admin role with `"bypass_mode": "pull_request"` so the maintainer can merge their own PRs; it is safe only while no agent credential holds the admin role:

```json
"bypass_actors": [ { "actor_id": 5, "actor_type": "RepositoryRole", "bypass_mode": "pull_request" } ]
```

Set the merge options to match the policy. The default is squash only, with branches deleted after merge, and the squash commit's default title set to the PR title:

```bash
gh api -X PATCH repos/{owner}/{repo} -F allow_squash_merge=true -F allow_merge_commit=false \
  -F allow_rebase_merge=false -F delete_branch_on_merge=true \
  -f squash_merge_commit_title=PR_TITLE -f squash_merge_commit_message=BLANK
```

GitHub's own defaults (`COMMIT_OR_PR_TITLE`, `COMMIT_MESSAGES`) give a one-commit PR that commit's subject instead of the PR title, and fill the body with every commit on the branch. A token without enough repository permission may get these fields back as `null`; report them as unchecked rather than unset. `PR_TITLE` and `BLANK` only set what a merge starts from when it doesn't name a title and body, such as a merge in the web UI; the policy still has the merging agent pass both (below), and a human merging in the UI writes the summary paragraph into the empty body.

 Keep required checks as code where the repo already does (for example `.github/settings.yml` with the Settings app); when a required check is persistently broken, change the list in a PR rather than bypassing it for one merge.

Check the current API fields before applying, since rulesets gain options: <https://docs.github.com/en/rest/repos/rules>.

## Agent credentials

- **Authoring agents:** each opens PRs from its own App or bot identity with `Contents: write` and `Pull requests: write`, never the maintainer's token, and never the admin or maintain role.
- **Reviewing agent:** a GitHub App or fine-grained token with `Pull requests: write` and `Contents: read`. Without `Contents: write` it cannot merge, so a review cannot become a merge. `Pull requests: write` still lets it approve, so it is told to post comment reviews only, with the verdict in the body, and a catch-all CODEOWNERS entry for the human keeps a stray approval from counting. Keep it off request-changes reviews too: GitHub keeps one blocking until that reviewer approves or someone with write access dismisses it, so a fixed PR would stay stuck. If a reviewer you don't control does request changes, dismiss that review only after checking each finding is fixed on the new head, and say so in the PR. Check the agent's shell too: an already signed-in `gh` gives it another route to write access.
- **Merging agent** (Q1 a, b, or d): its own bot or App identity, distinct from any approver, subject to the same ruleset.
- **Merge with the checked SHA.** Pass the head SHA the gates were checked on: the SHA the review covered, or after a clean rebase (see [review-loop.md](review-loop.md)) the new head. `gh api -X PUT repos/{owner}/{repo}/pulls/{n}/merge -f sha=<head-sha> -f merge_method=squash -f commit_title="$title (#{n})" -F commit_message=@<file>`, after `title=$(gh api repos/{owner}/{repo}/pulls/{n} --jq .title)`. The title and body follow the policy's commit format, so the squash commit doesn't depend on the repository defaults. Read the title from the PR rather than retyping it, and write the body to a file (`@<file>` reads it): Markdown backticks or `$(...)` typed inside double quotes run as a shell command, while an expanded variable does not. If the branch moved, GitHub answers `409` and nothing merges. Don't just swap in the new SHA and retry: review the new commits, or show the move was a clean rebase and check the gates again on the new head, then merge with that SHA.
- To test it, approve a PR in a sandbox repo, push a new commit, and merge with the old SHA. Expect a refusal.

## Merge queue or not

A merge queue tests each PR against the base plus the PRs ahead of it, then merges in order. That replaces the manual rebase-and-wait loop, but costs latency and CI time.

- Adopt one when merge contention is the bottleneck: roughly five to ten merges a day from several authors.
- Don't adopt one while required checks are flaky. A failing entry is removed and everything behind it rebuilds, so one flaky run turns into many.
- On GitHub, merge queues need an organization-owned repository (public, or private on Enterprise Cloud). A user-owned repository can't enable one.
- Set the queue's `merge_method` to the policy's method (`SQUASH` by default), so it matches `allowed_merge_methods` and the repository merge options.
- Adding a PR to the queue takes no commit title or body, so queued squash commits use the repository defaults: with `PR_TITLE` and `BLANK`, the PR title and an empty body. Write that into the policy in place of the explicit-body rule. Don't switch to `PR_BODY` for a queue: the PR body holds every template section, and all of them would land in the commit.
- Don't run a merge queue and a label-driven auto-merge workflow together; direct merge calls fail once the queue is required.

Below that volume, an agent merges directly once every gate holds, pinned to the head the gates were checked on: `gh pr merge <n> --squash --match-head-commit <head-sha> --subject "$title (#<n>)" --body-file <file>`, or the API call above. Both use squash, the default; change the method only if the policy names another. Don't use native auto-merge (`--auto`) for an agent merge under Q1 (a): it takes no expected head, and a push from an account with write access doesn't cancel it, so it can merge commits the PR reviewer never saw. Native auto-merge is fine only where the ruleset itself requires a fresh approval or a reviewer-verdict check on every new head (Q1 b or c); pass `--subject` and `--body-file` there too, or the commit falls back to the repository defaults.

## GitLab

Settings, Merge requests: "Pipelines must succeed", "All threads must be resolved", "Squash commits when merging: Require" with "Merge method: Fast-forward merge", so each merge request lands as one commit (the default), and "Enable 'Delete source branch' option by default". Settings, Repository, Protected branches: Allowed to push "No one", Allowed to merge "Maintainers". Merge request approvals: required approvals, "Prevent approval by author", "Prevent approvals by users who add commits", "Remove all approvals when commits are added". Code owner approval is set per protected branch.

## When the host can't enforce a rule

Write the gap into the policy and name what catches it. If the agent and the human share one account, for example, the host cannot tell their approvals apart: give the agent its own account, or record that the rule is prose only.
