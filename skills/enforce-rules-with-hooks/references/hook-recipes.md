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
| Repo root | `$CLAUDE_PROJECT_DIR` | Not set; use `git rev-parse --show-toplevel` from the session's working directory |
| Second stop | `stop_hook_active: true` | Check the docs for your version; guard with your own marker if there is none |

Exit 2 with the reason on stderr blocks a `PreToolUse` call in both. On `Stop`, exit 2 sends the agent back to work with the reason as its next instruction. Codex runs project hooks only after the user trusts them with `/hooks`, and asks again when a hook changes, so tell the user to do that once after installing.

### Shared guard script

One script serves both harnesses. Each rule is a function that returns an error message or `None`.

```python
#!/usr/bin/env python3
"""Agent PreToolUse guard for the rules listed in AGENTS.md ("Enforced rules").

A guard against habit, not a security boundary. Exit 2 blocks the tool call and shows
stderr to the agent; exit 0 lets it run.
"""
import json, os, re, subprocess, sys

PROTECTED = ("scripts/", ".githooks/", ".github/", "AGENTS.md")   # paths only humans change

def repo_root():
    return os.environ.get("CLAUDE_PROJECT_DIR") or subprocess.run(
        ["git", "rev-parse", "--show-toplevel"], capture_output=True, text=True).stdout.strip() or os.getcwd()

def edited_paths(tool_name, tool_input):
    if tool_name == "apply_patch":   # Codex: paths live in the patch text
        return re.findall(r"^\*\*\* (?:(?:Add|Update|Delete) File|Move to): (.+)$",
                          tool_input.get("command", ""), flags=re.M)
    path = tool_input.get("file_path") or tool_input.get("notebook_path")
    return [path] if path else []

def no_hook_bypass(command):
    c = command.lower()
    writes_history = "commit" in c or "push" in c   # reading `git config core.hooksPath` is fine
    if writes_history and any(m in c for m in ("--no-v", "hookspath", "--config-env", "git_config")):
        return ("Don't skip git hooks (no --no-verify, core.hooksPath override, or GIT_CONFIG_*). "
                "Fix what the hook reports instead.")

def no_protected_edit(paths, root):
    for p in paths:
        rel = os.path.relpath(os.path.join(root, p.strip()), root)
        if rel.startswith(PROTECTED) or rel in PROTECTED:
            return f"{rel} is a human-only path (see AGENTS.md). Ask the user before changing it."

def main():
    try:
        event = json.load(sys.stdin)
    except ValueError:
        print("hook: could not read the tool call; blocking to be safe.", file=sys.stderr)
        return 2
    name, tool_input = event.get("tool_name", ""), event.get("tool_input", {}) or {}
    root = repo_root()
    errors = []
    if name == "Bash":
        errors.append(no_hook_bypass(tool_input.get("command", "")))
    else:
        errors.append(no_protected_edit(edited_paths(name, tool_input), root))
    errors = [e for e in errors if e]
    if errors:
        print("\n".join(errors), file=sys.stderr)
        return 2
    return 0

if __name__ == "__main__":
    sys.exit(main())
```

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
"""Agent Stop hook: run the fast checks before the agent says it is done."""
import json, subprocess, sys

CHECK = ["make", "check"]   # the repo's fast check command

def main():
    event = json.load(sys.stdin)
    if event.get("stop_hook_active"):
        return 0   # already sent back once; let it stop and report
    changed = subprocess.run(["git", "status", "--porcelain"], capture_output=True, text=True).stdout.strip()
    if not changed:
        return 0
    res = subprocess.run(CHECK, capture_output=True, text=True)
    if res.returncode != 0:
        print(f"`{' '.join(CHECK)}` fails on your uncommitted changes. Fix it, or tell the user why not, "
              f"before finishing.\n{res.stdout[-2000:]}{res.stderr[-2000:]}", file=sys.stderr)
        return 2
    return 0

if __name__ == "__main__":
    sys.exit(main())
```

### Enable the git hooks from an agent hook

`core.hooksPath` isn't cloned, so a fresh clone (a new cloud session, say) runs no git hooks. A `PreToolUse` hook on `Bash` that sets it when unset, and only then, closes the gap:

```python
hooks_path = subprocess.run(["git", "config", "--get", "core.hooksPath"], cwd=root,
                            capture_output=True, text=True).stdout.strip()
if not hooks_path:
    subprocess.run(["git", "config", "core.hooksPath", ".githooks"], cwd=root, check=True)
elif hooks_path != ".githooks":
    print(f"core.hooksPath is {hooks_path}, so the repo's git hooks don't run. Ask the user.", file=sys.stderr)
```

## Git hooks

Plain scripts in `.githooks/`, made executable (`chmod +x`) and enabled with `git config core.hooksPath .githooks`. With a hook manager, call the same script from its config instead (below).

### commit-msg: conventional commits

```python
#!/usr/bin/env python3
"""commit-msg: the subject starts with a conventional commit type."""
import re, sys

TYPES = "feat|fix|docs|chore|refactor|test|perf|build|ci|style|revert"
subject = open(sys.argv[1], encoding="utf-8").readline().strip()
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

PROTECTED = ("scripts/", ".githooks/", ".github/", "AGENTS.md")
if os.environ.get("ALLOW_PROTECTED") == "1":   # the human sets this for their own commit
    sys.exit(0)
res = subprocess.run(["git", "diff", "--cached", "--name-only"], capture_output=True, text=True)
if res.returncode != 0:
    sys.exit("pre-commit: could not list staged files; blocking to be safe.")
hits = [p for p in res.stdout.splitlines() if p.startswith(PROTECTED) or p in PROTECTED]
if hits:
    sys.exit("These paths need the maintainer: " + ", ".join(hits) +
             ". Ask first; the maintainer commits them with ALLOW_PROTECTED=1.")
```

An escape hatch like `ALLOW_PROTECTED` is for humans. Block it in the agent guard (add `allow_protected` to the bypass markers) so an agent can't set it for itself.

### pre-push: no direct push to main

```python
#!/usr/bin/env python3
"""pre-push: changes reach main through a pull request."""
import sys

for line in sys.stdin:   # <local ref> <local sha> <remote ref> <remote sha>
    parts = line.split()
    if len(parts) == 4 and parts[2] in ("refs/heads/main", "refs/heads/master") and set(parts[1]) != {"0"}:
        sys.exit("Push a branch and open a pull request; don't push to main directly.")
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
echo 'not json' | python3 scripts/hooks/agent_guard.py; echo "exit $?"                                                                # expect 2

# commit-msg: replay a real bad subject from history.
git log --format=%s | grep -vE '^(feat|fix|docs|chore|refactor|test|perf|build|ci|style|revert)' | head -1 > /tmp/msg
python3 .githooks/commit-msg /tmp/msg; echo "exit $?"   # expect non-zero, with the fix named
```

Turn these into unit tests when the hook parses anything, so a later edit can't quietly break it.
