---
name: setup-auto-merge
description: Sets up pull requests that an agent merges by itself once enforced rules pass, for a repository, an Orca project, or an Orca workspace. Installs one checked merge command, the Claude Code, Codex, and Antigravity permissions to run only that command, and the git hooks and git service settings that back it up. Use when the user wants PRs to auto-merge, wants agents to merge unattended, asks whether the agent, the git service, or a git hook should enforce a merge rule, or sees an agent's merge blocked although the PR met the policy. Not for writing how PRs are raised, reviewed, and who may merge (use pr-review-and-merge-policy), or for turning other workflow rules into hooks (use enforce-rules-with-hooks).
---

# Set Up Auto-Merge

## Overview

An agent that may merge "when the rules hold" needs two things: something that checks the rules at the moment of the merge, and permission to run it without asking. Permission rules can't do the first job. They see the text of a command, never whether CI passed or the reviewed commit is still the head.

So the agent merges through one command, `merge-pr`, which reads the pull request, refuses unless every rule holds on the exact commit named, and squash-merges pinned to that commit. Each agent tool is allowed to run that command and denied the usual ways around it. Git hooks and the git service's own settings back it up.

Nothing in the rules depends on one git service. Only the adapter inside `merge-pr` does, so a later move replaces one class. It ships with a GitHub adapter.

## When to Use

- The user wants pull requests in a repository, an Orca project, or an Orca workspace to merge by themselves
- An agent stops at a prompt, or is refused, when it merges a PR that met the policy
- The user asks where a merge rule should be enforced: agent, git service, or git hook

**When NOT to use:**

- There is no written answer yet to who may merge and what review a PR needs. Use `pr-review-and-merge-policy` first; this skill enforces that answer.
- The policy says a human merges, or that only low-risk PRs merge without one. `merge-pr` can't judge risk; don't install it around that rule.
- The base branch has a merge queue. The queue makes the merge, and a direct merge fails.
- The rule isn't about merging. Use `enforce-rules-with-hooks`.

## The Process

### Step 1: Find the targets

| The user names | Set up |
| --- | --- |
| A repository | That repository |
| An Orca project | The repository, and every machine that has a clone of it |
| An Orca worktree | Its repository. A worktree shares the clone's hook setting, so it usually needs nothing of its own |
| An Orca folder workspace | Each repository attached to it, one at a time |

For anything in Orca, read [references/orca.md](references/orca.md). Stop when a target has no git service behind it: it has no pull requests to merge.

### Step 2: Read what is there

| What | Where |
| --- | --- |
| Merge policy, human-only paths | `AGENTS.md`, `CLAUDE.md`, `CODEOWNERS` |
| Who opens the agents' PRs | The author login on recent PRs, as `gh api` gives it (`.user.login`) |
| Check names, from a recent PR's head | `gh api repos/<owner>/<repo>/commits/<sha>/check-runs --jq '.check_runs[].name'` |
| Service rules on the base branch | `gh api repos/<owner>/<repo>/rules/branches/<base>` |
| Git hooks | `git config core.hooksPath`, or a hook manager's config |
| Which agent tools are used | `.claude/`, `.codex/`, `.agents/`, and what the user says |
| The reviewer | On recent PRs, from `gh api`: its login (an app's ends in `[bot]`), and how its verdict line starts. The verdict must be a new comment each time, not one it keeps editing, and must name the reviewed commit: at least 10 characters of it, and no other word of 7 or more hex digits. A long number, such as a run ID in a link, counts as one |

Report anything you couldn't read as unchecked.

Most `CODEOWNERS` patterns can go into `human_only` as they are, without the owners behind them: `/.github/`, `AGENTS.md` (at any depth), `*.tf`. `merge-pr` refuses a `*` in a path with folders, such as `/apps/*/deploy`. Use the folder above it, or list what it covers now (`git ls-files`) and tell the user that new matches stay with the service. A misspelled entry protects nothing and gives no warning, so find a file each entry covers in `git ls-files`, in the same upper and lower case.

**The reviewer needs an account of its own.** If it posts from the login the agent uses, the agent can write its own clean verdict. A separate account prevents an accidental self-review, not a deliberate one: someone who can write to the repository may still post a passing commit status, or edit what others wrote. `merge-pr` refuses an edited comment (it can't see an edited review), and a status can't outvote a check run. With no such reviewer, tell the user that the review rule can't be enforced, and don't continue until they choose what to do.

### Step 3: Give every rule an enforcer

Show this table filled in for the target. A rule nothing can enforce says "trust".

`merge-pr` enforces one kind of policy: the agent merges after a separate reviewer came back clean. If the policy also wants a human approval, `merge-pr` doesn't check that. The service has to require it, in a way that binds the agent's login, or don't go on.

| Rule | Main enforcer | Backed up by |
| --- | --- | --- |
| Opened by a listed author, not a draft, the right base | `merge-pr` | Nothing |
| Named checks passed on this commit, and no other check failed | `merge-pr` | Service: required checks |
| The reviewer was clean on this exact commit | `merge-pr` | Nothing |
| No open threads or requested changes; branch has the base tip | `merge-pr` | Service: thread resolution, up-to-date branch |
| Human-only paths are merged by a person | `merge-pr` refuses | Service: code owner review; a `pre-push` note |
| Squash, pinned to the checked commit | `merge-pr` | Service: squash only |
| No merging around `merge-pr` | Agent deny rules | Service: the rules above apply to every merge |
| Commit format, local tests | Git hooks | CI |
| The base branch is green; review rounds ran and findings were weighed; other gates in the policy | Trust | Nothing |

- **A git hook can't block or make a merge on the server.** It covers what happens before the push.
- **Service rules are the stronger lock where they bind the agent's login.** On GitHub, admins can be exempt or on a bypass list, and an agent often works as the maintainer. Check that before you call a rule enforced. Propose the missing ones; `pr-review-and-merge-policy` has the settings. The setup works without them, and the report then says so.
- **Don't add the service's own auto-merge as a second path.** It doesn't know the reviewer's verdict.

These rules are stricter than many written policies. If the policy disagrees, tell the user and change the policy with their yes, so the two don't contradict each other:

- A rebase makes a new commit, so it needs a new review, even when nothing in the diff changed. So does anything the reviewer says after its clean verdict.
- `merge-pr` always refuses human-only paths. The person who approves such a PR merges it.
- A required check has to succeed. Skipped or neutral isn't enough, even when another check with the same name succeeded.
- Every workflow run on the commit has to finish first, also one that has nothing to do with the required checks. A deploy waiting for approval holds the merge. Don't start `merge-pr` from a workflow run on the same commit: it would wait for itself.
- Any other failed or cancelled check blocks too. One from GitHub Actions blocks until that same check has run again without failing; a rerun that is still queued or running doesn't clear it. The exception: a check from another app that is rerun in place, or a commit status that goes back to pending, stops blocking as soon as it is pending. A GitHub Actions run that ended badly without a failed check to show for it, such as a cancelled one or one that never started, blocks until it is rerun successfully or a newer run of the same workflow and event succeeds; a skipped one doesn't clear it. A check that is always red, or a workflow that always fails to start, has to be fixed or removed first.
- Results are kept per workflow and event. A later manual run of a workflow can replace the result of an earlier manual run of it, but never one from a `push` or `pull_request` run.
- Each merge puts the other open PRs behind the base. Every one of them then needs an update, new checks, and a new review, so they merge one at a time.

### Step 4: Install `merge-pr`

Ask before each change on the user's machine or the service, naming the change. One yes doesn't cover the next one.

1. Copy [scripts/merge_pr.py](scripts/merge_pr.py), resolved from this skill's directory, to a place outside every checkout, so a PR branch can't change the copy that runs:

   ```bash
   mkdir -p ~/.local/bin
   install -m 555 "<absolute-skill-directory>/scripts/merge_pr.py" ~/.local/bin/merge-pr
   ```

   **After the script changes, install it again.** The installed file is a copy, so updating this skill or editing the script doesn't change it. Ask the user again first, then run the same commands on every machine that has `merge-pr`. The settings file stays as it is.

2. Write `~/.config/merge-pr.json`, one entry per repository. The script's header describes the fields. Use the names and wording from Step 2, not guesses: `clean` is how the line with the verdict starts. A repository without an entry is refused.

3. The commit body is the first paragraph under `## Summary` in the PR description, so the PR template needs that heading. `merge-pr` adds no trailers: where the repository requires `Signed-off-by` or `Co-authored-by` on the merged commit, don't go on until the user decides.

### Step 5: Allow it in each agent tool

Follow [references/agent-permissions.md](references/agent-permissions.md): one allow rule for `merge-pr` with the repository as its first argument, one for a read-only command that shows the pull request's head SHA, deny rules for the raw merge commands, and no agent writes to the command or its settings. These rules widen what an agent may do, so show the exact text and let the user add it or say yes to it.

Then write into the repository's merge rules that agents merge only with `merge-pr`, and drop any raw merge command shown there. An agent follows the command it is shown.

### Step 6: Decide what starts the merge

- **The session that opened the PR** runs `merge-pr` when the PR looks ready. This is the default and needs nothing more.
- **Unattended**, an Orca bot or a schedule does. See [references/orca.md](references/orca.md).

A `refused:` line is an instruction, not an error to retry: fix that cause or hand it over. Fixing means the work behind it: marking a draft ready, renaming a not-ready title, resolving a thread, or dismissing a review just to get past the refusal is a bypass. An `unknown:` line means the merge may have happened: look at the PR before doing anything else. A run merged only if it printed `merged <sha>`. Don't trust the agent's own exit code: agy, for one, exits 0 when a command was denied.

When the line names unfinished runs or a rerun, don't push a fix for it; the run has to end first. To `merge-pr`, a required check that GitHub shows as passed is still pending until every run on the commit has ended, so tell the user that the merge waits for the unfinished runs, not for that check. Before you tell the user that the check itself has passed, look at it on GitHub, or say that you haven't looked. The word in brackets is the status GitHub reports: `waiting` usually means a person has to approve a deployment, so tell the user now. With any other status, such as `queued` or `in_progress`, wait: the run is still going. If the same run still hasn't started an hour later, or has gone well past what that workflow usually takes (an hour, if you can't tell) without ending, stop waiting and tell the user which run it is. Don't cancel it yourself. A failed line that names no rerun doesn't prove that none is under way: GitHub may still be showing the old result.

When the line says a CI run ended without a result, look at the run itself: there is usually no failed check to open. The word in brackets is how it ended. `action_required` means a person has to approve the run, so tell the user. Don't rerun a cancelled run unless you know why it was cancelled, and tell the user instead; a workflow that failed to start usually needs a fix to its file, not a rerun.

### Step 7: Prove it

On a draft PR with a trivial change, from each agent tool, unattended if that is how it will run:

1. `merge-pr` runs without a prompt and prints `refused: the pull request is a draft`.
2. The same command for a repository with no entry merges nothing: the tool stops it, or `merge-pr` refuses it.
3. A raw merge command is denied. Use a PR number that doesn't exist.
4. If there are human-only paths, a draft that touches one is also refused for that path.
5. With the user's yes, make the PR ready, let the review and checks finish, and have the agent merge it. Expect `merged <sha>`.

Report the table from Step 3, each result, and what stays on trust. Always include this one: an agent signed in as someone who can merge may still find a way around `merge-pr`. A separate login with fewer rights is what closes that gap.

## Another git service

The rules, the settings, the permissions, and the hooks stay. In `merge_pr.py`, add one class with two methods and list it in `SERVICES`:

- `read(repo, number)` returns a `PullRequest`. Raise `Unreadable` for anything missing or cut short; a partial answer must never look complete.
- `merge(repo, number, sha, title, message)` squash-merges only if the head is still `sha`, and returns the new commit.

By their API docs, which nobody here has tried, pinning exists elsewhere: GitLab's merge call takes `sha` and `squash`, and Forgejo's and Gitea's takes `head_commit_id`. Repository names with more than one slash, as in GitLab subgroups, also need the argument check in `main` widened. Test the adapter against a throwaway repository before relying on it. The checks, the reviewer, and the service rules have to be set up again on the new service.

## Common Rationalizations

| Rationalization | Reality |
| --- | --- |
| "Just allow `gh pr merge`" | The rule sees the command, not the pull request. It allows red checks and `--admin` too. |
| "AGENTS.md says the agent may merge, so it will" | Prose isn't a permission. The tool still asks, or refuses when nobody is there to answer. |
| "The rebase was clean, so pass the old SHA" | The head moved, and the service refuses it. Ask for a review of the new commit. |
| "Put `merge-pr` in the repo so it is versioned" | Then a branch can change its own judge. Install a copy outside. |
| "The reviewer is down; loosen the settings for this one" | That is a person's decision, and a person can merge it by hand. |

## Red Flags

- A `clean` wording or human-only path that no test PR ever tripped
- An allow rule that names an interpreter, or stops at `merge-pr` without a repository
- The command or its settings inside a checkout, or writable by the agent
- A reviewer login that is also the agent's login
- A scheduled run reported as merged with no `merged <sha>` line
- An agent editing `~/.config/merge-pr.json` to get past a refusal
- The merge policy still showing a raw merge command

## Verification

- [ ] A written policy lets agents merge, and it matches what `merge-pr` enforces
- [ ] The user saw the enforcer table, with "trust" where nothing enforces a rule
- [ ] `merge-pr` and its settings are outside every checkout
- [ ] Each agent tool ran `merge-pr` unprompted, merged nothing in another repository, and was denied a raw merge
- [ ] One bad PR was refused and one good PR merged, or the report says which wasn't tried
- [ ] Every change to a machine, a tool, or the service had its own yes

## See Also

- `pr-review-and-merge-policy`: the policy this enforces, and the service settings
- `enforce-rules-with-hooks`: the git hooks, and agent hooks for commands a deny rule misses
