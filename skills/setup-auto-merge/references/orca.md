# Auto-merge in Orca

For Steps 1 and 6 of [setup-auto-merge](../SKILL.md). The commands and their behaviour come from Orca's own help and guides (`orca <command> --help`, `orca skills get orca-cli --reference automations`), read on 2026-12-23. Only the hook setting under "Hooks on every clone" was tried. Check a command before relying on it.

## Find the repositories

| Target | Command |
| --- | --- |
| Project | `orca project list`, then `orca project setups` for each machine and path. `no-provider` means no git service: stop |
| Worktree | `orca worktree current`, or `orca worktree show --worktree <selector>` |
| Folder workspace | `orca worktree ps --json`: the worktrees attached to the folder. Each one's repository is a separate setup with its own approvals |

For a folder workspace, finish with one table: repository, enforcers, proof result, gaps.

## Hooks on every clone

A worktree shares `core.hooksPath` with its clone. A new clone doesn't get it. Set it for each project setup, and add it to the repository's `orca.yaml` so new workspaces run it:

```yaml
scripts:
  setup: git config core.hooksPath .githooks
```

If there is a setup script already, add the line to it. With a hook manager, use its install command instead. Two limits: a workspace created with setup skipped doesn't run it, and scheduled automations skip it unless created with `--setup run`.

`merge-pr`, its settings, and the agent permissions belong to one machine. Install them on each host that will merge, and only there.

## Starting the merge unattended

**A bot that watches one pull request**, on GitHub only:

```bash
orca automations watch-pr <owner/repo>#<n> --bot <name> --for 2h --prompt '<prompt>'
```

It wakes once, on the first of: CI finished, a conflict, a merge, a close, a review, or a comment, or at its deadline.

- **A verdict posted by another bot, such as Codex, doesn't wake it.** The automations guide says another bot's or app's events never start a rule.
- **Once CI has finished, a new watch wakes at once**, so watching again is no way to wait for the reviewer. Use a timed run for that: `orca automations create --bot <name> --name <name> --once --by <ISO time> --prompt '<prompt>'`.
- It is deleted after it runs, so the prompt has to say what to set up next.

**A schedule**, on any git service: `orca automations create --trigger <schedule>`, with a prompt that goes through the open pull requests by the logins in `authors`. `merge-pr` refuses everyone else's.

Whichever you use, decide who updates the branches. After each merge the other pull requests are behind the base. Either their own sessions rebase them and ask for a new review, or the prompt lets the run do that for one pull request at a time. Without either, the first merge of a night is the last.

Put this in either prompt. The last paragraph is for a watch; a schedule takes the one below it instead:

```text
Read the pull request's head SHA with this command, then merge with the next one, exactly as written:
gh pr view <n> --repo <owner/repo> --json headRefOid
/Users/me/.local/bin/merge-pr <owner/repo> <n> <full head sha>
Report it as merged only if it exits 0 and prints "merged <sha>".
If it prints "unknown:", look at the pull request and report what you find; change nothing.
Otherwise report every "refused:" line. Fix failing checks and review findings only on a branch
no other session is working on, and after pushing a fix ask <reviewer> for a new review. Leave drafts
and not-ready titles alone. Don't resolve a thread or dismiss a review just to get past a refusal.
When a line names unfinished runs or a rerun, don't push a fix for it: it counts as a check that is
still running. To merge-pr, a required check that GitHub shows as passed is still pending until every
run on the commit has ended. If one of those runs is "waiting", also tell the owner now, because a
person usually has to approve it.
When a line says a CI run ended without a result, look at that run and tell the owner how it ended.
Don't rerun a cancelled run unless you know why it was cancelled, and don't push a commit only to
start CI again.
Tell the owner about a "waiting" run or a run without a result only once for the same pull request,
commit, run and reason. A new commit, another run or another reason is news. If you can't tell
whether the owner already knows, tell them.
Don't merge any other way, and don't change merge-pr or its settings.

This is attempt 1 of <k>. If the only thing missing is a check or a review that is still running, or
you pushed a fix, create one timed run for <minutes> later with this same prompt and the attempt
number raised by one. Add to that prompt what the owner was already told: run, commit and reason.
On the last attempt, set nothing and tell the owner that you stopped trying and why, even if they
already know the reason.
```

For a schedule, the next run is the retry, and an extra timed run would only collide with it:

```text
If a check or a review is still running, leave the pull request for the next run. If it was already
waiting on the same commit <hours> ago, tell the owner, also only once: a wait that long is a new
reason, even if they already know the refusal. Don't do this for a run they already know is "waiting".
Before telling the owner about a refusal, a run, a check or a review, look for it in <notes file>.
After telling them, add it there with its pull request, commit, reason and the current UTC date and
time. The next runs tell from the first note for that commit and reason how long it has been waiting.
Except on drafts and not-ready titles, if <reviewer> has not reviewed the current commit, read the pull
request's description, comments, reviews, requested reviewers and reactions. If nothing there or in the
notes shows that a review of that commit was requested or starts by itself, ask <reviewer> for one. Then
tell the owner that you asked, and add that note too; having asked is a new reason, so the wait counts
from this note. Ask only once for the same pull request and commit: from then on it counts as a review
that is still running. If you can't tell whether one was requested, don't ask, and report the pull
request instead.
Start your report with what is new. Put refusals the owner already knows about in one last line that
still names each pull request and reason.
```

If `<reviewer>` reviews every new commit without being asked, add a line to this prompt that says so and tells the runs not to ask for a review; without that line, they can ask for a second review of each commit.

By default, a bot's scheduled run posts its report in the bot's Chat, or in the other chat or thread the schedule was created from, so the owner sees one report per run.

A bot's scheduled run starts in the bot's own folder by default, so make `<notes file>` a full path there. For a schedule without a bot, use any fixed folder outside every checkout that the agent may write to. A run that can't read or write it tells the owner again, which is better than a missed message.

The run uses the bot's or automation's agent, so that tool needs the permissions from [agent-permissions.md](agent-permissions.md), including one for each other command the prompt leads to, such as `gh pr list` for a schedule. Don't count on what happens without a rule. Tested with `merge-pr` and `gh pr view` only, as noted there: Claude Code's default mode ran neither unattended without a rule, its auto mode still ran `merge-pr`, and agy ran `merge-pr` for a repository without a rule in one of two tests. Unless the service blocks direct pushes to the base branch for this login, allow no pushes and take the sentence about fixes out of the prompt.
