# Auto-merge in Orca

For Steps 1 and 6 of [setup-auto-merge](../SKILL.md). Check a command with `orca <command> --help` before relying on it.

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

- **A verdict posted by another bot doesn't wake it.** Orca doesn't start rules on other bots' events. If the reviewer, such as Codex, answers after CI finished, only the deadline wakes the bot, so keep `--for` short.
- It is deleted after it runs, so the prompt has to say when to watch again.

**A schedule**, on any git service: `orca automations create --trigger <schedule>`, with a prompt that goes through the open pull requests.

Put this in either prompt:

```text
Read the pull request's head SHA, then run exactly:
/Users/me/.local/bin/merge-pr <owner/repo> <n> <full head sha>
Report it as merged only if the output has a line "merged <sha>".
Otherwise report every "refused:" line. Fix what you can on the branch. Don't merge any other
way, and don't change merge-pr or its settings.
If the only thing missing is a check or a review that is still running, wait and try again,
at most <k> times, then tell the owner.
```

The run uses the bot's or automation's agent, so that tool needs the permissions from [agent-permissions.md](agent-permissions.md).
