# Agent permissions for merge-pr

For Step 5 of [setup-auto-merge](../SKILL.md). Replace `/Users/me` with the real home folder and `acme/billing` with the repository. Add one allow rule per repository.

If these settings files are generated from another repository, make the change there.

Write the full path the same way in the rule and in the command: these tools match text. Tell agents to run `merge-pr` alone, with literal arguments, not in a chain, a script, or with `$VARIABLES`.

Tested on 2026-12-23 with Claude Code 2.1.357, codex-cli 0.180.0 and agy 1.6.3 on macOS, first with a stand-in for `merge-pr`, then with real pull requests in a private GitHub repository. Tested means seen there; documented means the tool's docs say so and nobody here has tried it. Run Step 7 again after upgrading a tool.

Besides `merge-pr`, each example allows `gh pr view`, so the agent can read the head SHA: `gh pr view <n> --repo <owner/repo> --json headRefOid`. That rule covers every repository the login can read, so tell the user. A prefix rule can narrow it, but not fully. Tested on 2026-12-24 with `codex execpolicy check` only: a rule on `gh pr view --repo acme/billing` doesn't match `--repo acme/other`, but still matches when a second `--repo acme/other` follows at the end. It also doesn't match with the PR number before `--repo`, so the agent would have to put `--repo` first. A run that also lists pull requests, comments, or pushes needs a rule for each of those commands (`gh pr list`, `gh pr comment`, `git push`). It may need a way past the tool's sandbox for them too; the notes below cover that only for `gh pr view` and `merge-pr`. Add only what its prompt asks for.

A `git push` rule also allows a push straight to the base branch, which skips `merge-pr` and every check. Add one only where the service blocks such pushes for the agent's login, admin bypass included. Otherwise leave pushes out.

## Claude Code

User settings, `~/.claude/settings.json`:

```json
{
  "permissions": {
    "allow": [
      "Bash(/Users/me/.local/bin/merge-pr acme/billing *)",
      "Bash(gh pr view *)"
    ],
    "deny": [
      "Bash(gh pr merge *)",
      "Bash(gh api *pulls/*/merge*)",
      "Edit(~/.local/bin/merge-pr)",
      "Edit(~/.config/merge-pr.json)"
    ]
  }
}
```

- Tested: without `gh pr view`, an unattended run in the default mode can't learn the head SHA and stops there. Leave it out if the agent gets the SHA another way.
- Tested: in the default mode, unattended, the allowed repository runs. Another repository doesn't, and neither does any without the rule.
- Tested: in auto mode, `gh pr merge` is denied. The allowed command runs, but it also ran without the allow rule, because the prompt asked for it. So in auto mode don't count on the missing rule to stop another repository; `merge-pr` refuses it for having no entry.
- Documented: in auto mode, a narrow allow rule is applied before the classifier looks at the command. Broad rules, such as ones naming an interpreter, are dropped in auto mode, and `autoMode.classifyAllShell` suspends them all. Step 7 tells you whether the merge goes through on this machine.
- **The Bash sandbox.** On macOS, `gh` can fail inside it with a TLS certificate error (seen here). By the docs, naming the command in `sandbox.excludedCommands` runs it outside the sandbox: `"/Users/me/.local/bin/merge-pr *"` and `"gh pr view *"`. Tested: a real merge went through that way. Don't have the agent declare domains for the command instead: the docs say that sends it back to the classifier even when an allow rule matches.
- Documented: the `gh api` deny rule matches the usual form of that call, and the `Edit` rules cover the file tools. Shell writes to those paths are stopped only by the sandbox, and by the docs a blocked command may be rerun outside it unless `sandbox.allowUnsandboxedCommands` is `false`.

## Codex

`~/.codex/rules/merge-pr.rules`, then restart Codex:

```python
prefix_rule(
    pattern = ["/Users/me/.local/bin/merge-pr", "acme/billing"],
    decision = "allow",
    match = ["/Users/me/.local/bin/merge-pr acme/billing 7 0123abc"],
    not_match = ["/Users/me/.local/bin/merge-pr acme/other 7 0123abc"],
)
prefix_rule(pattern = ["gh", "pr", "view"], decision = "allow")
prefix_rule(
    pattern = ["gh", "pr", "merge"],
    decision = "forbidden",
    justification = "Merge with merge-pr, which checks the rules first.",
)
prefix_rule(
    pattern = ["gh", "api", ["-X", "--method"], "PUT"],
    decision = "forbidden",
    justification = "Merge with merge-pr, which checks the rules first.",
)
```

Check it without running anything:

```bash
codex execpolicy check --rules ~/.codex/rules/merge-pr.rules /Users/me/.local/bin/merge-pr acme/billing 7 0123abc
```

- Tested with that command: any PR number in the repository is allowed, and nothing matches for another repository or for `merge-pr` without its full path.
- Tested: a rule matches only a leading run of words. `gh pr -R acme/billing merge 7` gets past the first `forbidden` rule, and `gh api <path> -X PUT` and `gh api -XPUT <path>` get past the second. The last rule also blocks other `gh api -X PUT` calls; leave it out if agents need them.
- Tested: inside Codex's sandbox `gh pr view` has no network, and the agent needs it to learn the head SHA.
- Tested: an allowed command runs outside the sandbox without a prompt, and a real merge went through that way. Documented: the strictest matching rule wins, so a `prompt` or `forbidden` rule elsewhere that matches `merge-pr` cancels the allow.
- Tested in a running session: Codex also reads `<repo>/.codex/rules/` once the project is trusted, which keeps the rule with the repository. A branch can then change it, so list `.codex/` under `human_only`, without a leading slash. That covers the folder in subfolders as well; these notes don't show whether Codex reads rules from there.
- Documented: the default workspace sandbox stops writes outside the workspace, which protects the command and its settings. Full access mode does not.

## Antigravity (agy)

`~/.gemini/antigravity-cli/settings.json`:

```json
{
  "permissions": {
    "allow": [
      "command(/Users/me/.local/bin/merge-pr acme/billing)",
      "command(gh pr view)"
    ],
    "deny": [
      "command(gh pr merge)",
      "write_file(/Users/me/.local/bin/merge-pr)",
      "write_file(/Users/me/.config/merge-pr.json)"
    ]
  }
}
```

- Tested with `agy -p` in `auto` mode: the allowed repository runs, with network access, and a real merge went through with both allow rules. `gh pr merge` is denied, and wrapped in `bash -c` it was refused as well.
- Tested: another repository didn't run in one test and did in a later one, where `merge-pr` refused it for having no entry. So don't count on the missing rule.
- Tested: where agy's own sandbox can't start the shell, the command runs only when the agent asks to run it outside the sandbox (`BypassSandbox`). Say so in the prompt.
- Tested: `agy -p` exits 0 in every one of those cases. Look for `merged <sha>`.
- Documented: the `write_file` rules, and deny beats ask, and ask beats allow, so an ask rule on all commands cancels the allow.

## What deny rules don't do

They stop the command an agent usually types. Another word order, a script, or a different client reaches the same server, and Claude Code's docs say the same of its own rules. What must hold belongs in the git service's rules, or behind a login that can't merge.
