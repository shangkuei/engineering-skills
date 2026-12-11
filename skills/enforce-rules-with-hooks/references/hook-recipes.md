# Hook recipes

Templates for Steps 4 to 6 of [enforce-rules-with-hooks](../SKILL.md). Adapt the rule logic; keep the contract (message names the fix, exit codes, fail closed on blocking rules). The scripts use Python 3 with the standard library only, so they run on macOS and Linux without installs. Check the harness docs before relying on an event or field this file doesn't show; hook formats change between releases.

## Agent hooks

### What the harness sends

Both Claude Code and Codex pipe one JSON object to the hook on stdin.

| Field | Claude Code | Codex |
|-------|-------------|-------|
| `hook_event_name` | `PreToolUse`, `PostToolUse`, `Stop`, ... | Same names |
| `tool_name` | `Bash`, `Edit`, `Write`, `NotebookEdit`, MCP tools as `mcp__server__tool` | `Bash` for shell; `apply_patch` for file edits (a matcher of `Edit` or `Write` also hits it) |
| Shell command | `tool_input.command` | `tool_input.command` |
| Edited file | `tool_input.file_path` | Inside the patch in `tool_input.command`, on `*** Add File:`, `*** Update File:`, `*** Delete File:`, and `*** Move to:` lines |
| Working directory | `cwd` on stdin; the project root is `$CLAUDE_PROJECT_DIR` | `cwd` on stdin; no root variable, so use `git rev-parse --show-toplevel` from `cwd`. Patch paths are relative to `cwd` |
| Second stop | `stop_hook_active: true` | `stop_hook_active: true` |

Sources: the [Claude Code hooks reference](https://code.claude.com/docs/en/hooks) and the [Codex hooks page](https://learn.chatgpt.com/docs/hooks), both read 2026-12-11. Re-check the Codex column against the docs for the installed version.

Exit 2 with the reason on stderr blocks a `PreToolUse` call in both. On `Stop`, exit 2 sends the agent back to work with the reason as its next instruction. Any other non-zero exit is a non-blocking error, so a crashing guard lets the call through; catch every exception and exit 2. On exit 0, plain stderr does not reach the model. To warn an agent without blocking, use the harness's JSON output (Claude Code's `hookSpecificOutput.additionalContext`, for one) or exit 2 from `PostToolUse`, which reports after the tool ran. Codex runs project hooks only after the user trusts them with `/hooks`, and asks again when a hook changes, so tell the user to do that once after installing.

### Shared guard script

One script serves both harnesses. Each rule is a function that returns an error message or `None`.

```python
#!/usr/bin/env python3
"""Agent PreToolUse guard for the rules listed in AGENTS.md ("Enforced rules").

A guard against habit, not a security boundary. Exit 2 blocks the tool call and shows
stderr to the agent; exit 0 lets it run. Any error blocks, so a bug never reads as a pass.
"""
import json, os, re, shlex, subprocess, sys

# Paths only humans change. Include the hook wiring and scripts, or an agent can unwire the guard.
PROTECTED_DIRS = ("scripts/", ".githooks/", ".github/", ".claude/", ".codex/")
PROTECTED_FILES = ("AGENTS.md", "CLAUDE.md")
BYPASS_MARKERS = ("--no-veri", "hookspath", "--config-env", "git_config", "allow_protected")
HOOKS_PATH = ".githooks"

def repo_root(cwd):
    return os.environ.get("CLAUDE_PROJECT_DIR") or subprocess.run(
        ["git", "rev-parse", "--show-toplevel"], cwd=cwd, capture_output=True, text=True).stdout.strip() or cwd

def git_calls(command):
    """(subcommand, words) for each `git commit` or `git push` in the command, message values dropped."""
    if "git" not in command:
        return []
    lexer = shlex.shlex(command, posix=True, punctuation_chars=";&|()")
    lexer.whitespace_split = True
    try:
        words = list(lexer)
    except ValueError:   # unbalanced quotes, e.g. an apostrophe in a heredoc: fall back to plain words
        words = command.split()
    segments = [[]]
    for w in words:   # split chained commands, so `git commit -m x && ls -n` is two commands
        segments.append([]) if set(w) <= set(";&|()") else segments[-1].append(w)
    calls = []
    for seg in segments:
        sub = next((w for w in seg if w in ("commit", "push")), None)
        if "git" not in seg or not sub:
            continue
        kept, skip = [], False
        for w in seg:   # drop -m/-F values: a message may mention --no-verify
            if skip:
                skip = False
            elif sub == "commit" and re.fullmatch(r"-[a-zA-Z]*[mF]", w) or w in ("--message", "--file"):
                kept.append(w); skip = True
            elif not w.startswith(("--message=", "--file=")) and not re.match(r"-[a-zA-Z]*[mF].", w):
                kept.append(w)
        calls.append((sub, [w.lower() for w in kept]))
    return calls

def no_hook_bypass(calls):
    for sub, words in calls:
        # `git commit -n` (alone or in a cluster such as -nm) is --no-verify; `git push -n` is a dry run.
        short_n = sub == "commit" and any(re.fullmatch(r"-[a-z]*n[a-z]*", w) for w in words)
        if short_n or any(m in w for w in words for m in BYPASS_MARKERS):
            return ("Don't skip git hooks (no --no-verify or -n, core.hooksPath override, GIT_CONFIG_*, "
                    "or ALLOW_PROTECTED). Fix what the hook reports instead.")

def git_hooks_enabled(calls, root):
    if not calls:
        return None
    hooks_path = subprocess.run(["git", "config", "--get", "core.hooksPath"], cwd=root,
                                capture_output=True, text=True).stdout.strip()
    if not hooks_path:   # not cloned, so a fresh clone runs no git hooks; ask, don't set it silently
        return f"The repo's git hooks are off in this clone. Run `git config core.hooksPath {HOOKS_PATH}`, then retry."
    if hooks_path != HOOKS_PATH:
        return f"core.hooksPath is {hooks_path}, so the repo's git hooks don't run. Ask the user."

def no_protected_edit(paths, cwd, root):
    root = os.path.realpath(root)
    for p in paths:   # Codex patch paths are relative to the session cwd; realpath handles /private on macOS
        rel = os.path.relpath(os.path.realpath(os.path.join(cwd, p.strip())), root)
        if rel in PROTECTED_FILES or rel.startswith(PROTECTED_DIRS):
            return f"{rel} is a human-only path (see AGENTS.md). Ask the user before changing it."

def edited_paths(tool_name, tool_input):
    if tool_name == "apply_patch":   # Codex: paths live in the patch text
        return re.findall(r"^\*\*\* (?:(?:Add|Update|Delete) File|Move to): (.+)$",
                          tool_input.get("command") or "", flags=re.M)
    path = tool_input.get("file_path") or tool_input.get("notebook_path")
    return [path] if path else []

def check(event):
    if not isinstance(event, dict):
        raise ValueError("hook input is not a JSON object")
    cwd = event.get("cwd") or os.getcwd()
    root = repo_root(cwd)
    name, tool_input = event.get("tool_name") or "", event.get("tool_input") or {}
    if name == "Bash":
        calls = git_calls(tool_input.get("command") or "")
        return no_hook_bypass(calls) or git_hooks_enabled(calls, root)
    return no_protected_edit(edited_paths(name, tool_input), cwd, root)

def main():
    try:
        error = check(json.load(sys.stdin))
    except Exception as e:   # fail closed: exit 1 would let the tool call run
        error = f"hook: could not check this tool call ({e}); blocking to be safe."
    if error:
        print(error, file=sys.stderr)
        return 2
    return 0

if __name__ == "__main__":
    sys.exit(main())
```

`git_hooks_enabled` covers the gap that `core.hooksPath` isn't cloned, so a fresh clone (a new cloud session, say) runs no git hooks. It blocks and names the command rather than changing git config behind the user's back, so the step shows up in the transcript. Drop it if the repo uses a hook manager that installs itself.

### Wiring

`.claude/settings.json`:

```json
{
  "hooks": {
    "PreToolUse": [
      {
        "matcher": "Bash|Edit|Write|NotebookEdit",
        "hooks": [{ "type": "command", "command": "python3 \"$CLAUDE_PROJECT_DIR\"/scripts/hooks/agent_guard.py" }]
      }
    ]
  }
}
```

`.codex/hooks.json`:

```json
{
  "hooks": {
    "PreToolUse": [
      {
        "matcher": "Bash|apply_patch",
        "hooks": [{ "type": "command", "command": "python3 \"$(git rev-parse --show-toplevel)\"/scripts/hooks/agent_guard.py" }]
      }
    ]
  }
}
```

### Stop hook: don't finish without the checks

Blocks the end of a turn when files changed since the last commit and the check command hasn't passed on them. It lets the agent stop the second time, so it never loops.

```python
#!/usr/bin/env python3
"""Agent Stop hook: run the fast checks before the agent says it is done.

Limit: it checks uncommitted changes only, so work the agent already committed passes. To cover
that too, diff against the merge base (`git diff --quiet origin/main...HEAD`) instead.
"""
import json, subprocess, sys

CHECK = ["make", "check"]   # the repo's fast check command

def check(event):
    if isinstance(event, dict) and event.get("stop_hook_active"):
        return None   # already sent back once; let it stop and report
    status = subprocess.run(["git", "status", "--porcelain"], capture_output=True, text=True)
    if status.returncode != 0:
        raise RuntimeError("git status failed")
    if not status.stdout.strip():
        return None
    res = subprocess.run(CHECK, capture_output=True, text=True)
    if res.returncode != 0:
        return (f"`{' '.join(CHECK)}` fails on your uncommitted changes. Fix it, or tell the user why not, "
                f"before finishing.\n{res.stdout[-2000:]}{res.stderr[-2000:]}")

def main():
    try:
        event = json.load(sys.stdin)
    except ValueError:
        event = {}
    try:
        error = check(event)
    except Exception as e:   # fail closed: exit 1 would let the agent stop unchecked
        error = f"Could not run the checks ({e}). Run `{' '.join(CHECK)}` yourself before finishing."
    if error:
        print(error, file=sys.stderr)
        return 2
    return 0

if __name__ == "__main__":
    sys.exit(main())
```

## Git hooks

Plain scripts in `.githooks/`, made executable (`chmod +x`) and enabled with `git config core.hooksPath .githooks`. With a hook manager, call the same script from its config instead (below).

### commit-msg: conventional commits

```python
#!/usr/bin/env python3
"""commit-msg: the subject starts with a conventional commit type."""
import re, sys

TYPES = "feat|fix|docs|chore|refactor|test|perf|build|ci|style|revert"
lines = open(sys.argv[1], encoding="utf-8").read().splitlines()
subject = next((l.strip() for l in lines if l.strip() and not l.startswith("#")), "")
if subject.startswith(("Merge ", "Revert \"", "fixup! ", "squash! ")):
    sys.exit(0)
if not re.match(rf"^({TYPES})(\([\w./-]+\))?!?: \S", subject):
    sys.exit(f"Commit subject must start with a type, as in `fix: handle an empty cart` "
             f"(types: {TYPES.replace('|', ', ')}). Got: `{subject}`")
```

### pre-commit: paths only humans change

```python
#!/usr/bin/env python3
"""pre-commit: block staged changes to human-only paths unless the human allows it."""
import os, subprocess, sys

PROTECTED_DIRS = ("scripts/", ".githooks/", ".github/", ".claude/", ".codex/")
PROTECTED_FILES = ("AGENTS.md", "CLAUDE.md")
if os.environ.get("ALLOW_PROTECTED") == "1":   # the human sets this for their own commit
    sys.exit(0)
# --no-renames lists both sides of a move, so moving a protected file out still counts.
res = subprocess.run(["git", "diff", "--cached", "--name-only", "--no-renames"], capture_output=True, text=True)
if res.returncode != 0:
    sys.exit("pre-commit: could not list staged files; blocking to be safe.")
hits = [p for p in res.stdout.splitlines() if p in PROTECTED_FILES or p.startswith(PROTECTED_DIRS)]
if hits:
    sys.exit("These paths need the maintainer: " + ", ".join(hits) +
             ". Ask first; the maintainer commits them with ALLOW_PROTECTED=1.")
```

An escape hatch like `ALLOW_PROTECTED` is for humans. The agent guard lists `allow_protected` among its bypass markers so an agent can't set it for itself.

### pre-push: no direct push to main

```python
#!/usr/bin/env python3
"""pre-push: changes reach main through a pull request, and main is never deleted."""
import sys

for line in sys.stdin:   # <local ref> <local sha> <remote ref> <remote sha>
    parts = line.split()
    if len(parts) == 4 and parts[2] in ("refs/heads/main", "refs/heads/master"):
        sys.exit("Push a branch and open a pull request; don't push to or delete main directly.")
```

Git passes the resolved refs on stdin, so the check holds however the push was spelled (`git push origin HEAD:main`, `--all`, a refspec). Don't parse the command line.

## Adding to an existing hook manager

Point the manager at the same script rather than copying its logic.

lefthook (`lefthook.yml`):

```yaml
commit-msg:
  commands:
    conventional:
      run: python3 .githooks/commit-msg {1}
```

pre-commit framework (`.pre-commit-config.yaml`):

```yaml
repos:
  - repo: local
    hooks:
      - id: conventional-commit
        name: conventional commit subject
        entry: python3 .githooks/commit-msg
        language: system
        stages: [commit-msg]
```

husky (`.husky/commit-msg`):

```sh
python3 .githooks/commit-msg "$1"
```

## Proving a hook

```bash
# Agent hook: feed it the JSON the harness would send.
echo '{"tool_name":"Bash","tool_input":{"command":"git push --no-verify"}}' | python3 scripts/hooks/agent_guard.py; echo "exit $?"   # expect 2
echo '{"tool_name":"Bash","tool_input":{"command":"git push"}}' | python3 scripts/hooks/agent_guard.py; echo "exit $?"               # expect 0
echo '{"tool_name":"Bash","tool_input":{"command":"git commit -nm wip"}}' | python3 scripts/hooks/agent_guard.py; echo "exit $?"     # expect 2
echo '{"tool_name":"Bash","tool_input":{"command":"git commit -m \\"docs: explain --no-verify\\""}}' | python3 scripts/hooks/agent_guard.py; echo "exit $?"   # expect 0
echo 'not json' | python3 scripts/hooks/agent_guard.py; echo "exit $?"                                                                # expect 2

# commit-msg: replay a real bad subject from history.
git log --format=%s | grep -vE '^(feat|fix|docs|chore|refactor|test|perf|build|ci|style|revert|Merge |Revert )' | head -1 > /tmp/msg
test -s /tmp/msg || echo "no bad subject in history; write one by hand"
python3 .githooks/commit-msg /tmp/msg; echo "exit $?"   # expect non-zero, with the fix named
```

Turn these into unit tests when the hook parses anything, so a later edit can't quietly break it.
