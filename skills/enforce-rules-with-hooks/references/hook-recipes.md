# Hook recipes

Templates for Steps 4 to 6 of [enforce-rules-with-hooks](../SKILL.md). Adapt the rule logic; keep the contract (message names the fix, exit codes, fail closed on blocking rules). The scripts use Python 3 with the standard library only, so they run on macOS and Linux without installs. Check the harness docs before relying on an event or field this file doesn't show; hook formats change between releases.

## Agent hooks

### What the harness sends

Claude Code, Codex, and Antigravity (CLI `agy`, App, and IDE) each pipe one JSON object to the hook on stdin. Claude Code and Codex share a shape; Antigravity differs in field names and in how a hook answers.

| | Claude Code | Codex | Antigravity |
|-|-------------|-------|-------------|
| Project config | `.claude/settings.json` | `.codex/hooks.json` | `.agents/hooks.json`, keyed by a hook name you choose |
| Events | `PreToolUse`, `PostToolUse`, `Stop`, ... | Same names | `PreToolUse`, `PostToolUse`, `Stop`, `SessionStart`, `PreInvocation`, `PostInvocation` |
| Shell tool | `Bash` | `Bash` | `run_command` |
| Shell command | `tool_input.command` | `tool_input.command` | `toolCall.args.CommandLine` |
| Edit tools | `Edit`, `Write`, `NotebookEdit` | `apply_patch` (a matcher of `Edit` or `Write` also hits it) | `write_file`, `edit_file` |
| Edited file | `tool_input.file_path` | Inside the patch in `tool_input.command`, on `*** Add File:`, `*** Update File:`, `*** Delete File:`, and `*** Move to:` lines, relative to `cwd` | `toolCall.args.Path` |
| Working directory | `cwd`; the project root is `$CLAUDE_PROJECT_DIR` | `cwd`; no root variable, so run `git rev-parse --show-toplevel` from `cwd` | `cwd` (the agent's working directory) and `workspacePaths` |
| Block a tool call | Exit 2, reason on stderr | Exit 2, reason on stderr | Print `{"decision": "deny", "reason": "..."}` and exit 0 |
| Keep the agent going at `Stop` | Exit 2, reason on stderr | Exit 2, reason on stderr | Print `{"decision": "continue", "reason": "..."}` |
| Already sent back once | `stop_hook_active: true` | `stop_hook_active: true` | `continuationActive: true` |
| Trust | Runs from committed settings | Runs only after the user trusts it with `/hooks`, and again after each change | Not documented |

Sources: the [Claude Code hooks reference](https://code.claude.com/docs/en/hooks), the [Codex hooks page](https://learn.chatgpt.com/docs/hooks), and the [Antigravity hooks page](https://antigravity.google/docs/hooks), all read 2026-12-11. Re-check the Codex and Antigravity columns against the docs for the installed version. Antigravity's docs don't say what a crashing hook does, so its guard catches every error and answers `deny` itself.

Since the three differ only at the edges, write one guard with a small adapter: read the command or path from whichever shape arrived, run the same rules, and answer in that harness's form. Pass `--harness antigravity` from `.agents/hooks.json` so the script never has to guess.

Exit 2 with the reason on stderr blocks a `PreToolUse` call in Claude Code and Codex. On `Stop`, exit 2 sends the agent back to work with the reason as its next instruction. Any other non-zero exit is a non-blocking error, so a crashing guard lets the call through; catch every exception and exit 2. On exit 0, plain stderr does not reach the model. To warn an agent without blocking, use the harness's JSON output (Claude Code's `hookSpecificOutput.additionalContext`, for one) or exit 2 from `PostToolUse`, which reports after the tool ran. Codex runs project hooks only after the user trusts them with `/hooks`, and asks again when a hook changes, so tell the user to do that once after installing.

### Shared guard script

One script serves all three harnesses. Each rule is a function that returns an error message or `None`. A complete working example, with tests, is `scripts/agent_guard.py` and `evals/routing/test_hooks.py` in the [engineering-skills repository](https://github.com/shangkuei/engineering-skills).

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
HOOKS_PATH = ".githooks"
# Bypass classes, matched only where git reads them, so a message or branch name that mentions one passes.
# Environment variables that hand git extra config, plus the human-only escape hatch below.
BYPASS_ENV = re.compile(r"GIT_CONFIG(_PARAMETERS|_COUNT|_GLOBAL|_SYSTEM|_KEY_\d+|_VALUE_\d+)?$|ALLOW_PROTECTED$")
# Words that may come before git: wrappers, and shell keywords such as `if git push ...; then`.
PREFIXES = ("sudo", "command", "env", "exec", "time", "nohup", "if", "then", "elif", "else", "while", "until",
            "do", "!", "{")
# Global options whose value may be the next word (git matches these exactly, with no abbreviations).
GLOBAL_WITH_VALUE = ("-c", "-C", "--git-dir", "--work-tree", "--namespace", "--config-env", "--super-prefix",
                     "--attr-source", "--shallow-file")
# Long options of `git commit -h` and `git push -h`: 1 takes a value that may be the next word, 0 takes none,
# and "?" takes one only after `=`. Git accepts any unambiguous prefix, and --no-<name> for each of them.
LONG = {
    "commit": {"quiet": 0, "verbose": 0, "file": 1, "author": 1, "date": 1, "message": 1, "reedit-message": 1,
               "reuse-message": 1, "fixup": 1, "squash": 1, "reset-author": 0, "trailer": 1, "signoff": 0,
               "template": 1, "edit": 0, "cleanup": 1, "status": 0, "gpg-sign": "?", "all": 0, "include": 0,
               "interactive": 0, "patch": 0, "only": 0, "verify": 0, "dry-run": 0, "short": 0, "branch": 0,
               "ahead-behind": 0, "porcelain": 0, "long": 0, "null": 0, "amend": 0, "post-rewrite": 0,
               "untracked-files": "?", "pathspec-from-file": 1, "pathspec-file-nul": 0, "allow-empty": 0,
               "allow-empty-message": 0},
    "push": {"verbose": 0, "quiet": 0, "repo": 1, "all": 0, "branches": 0, "mirror": 0, "delete": 0, "tags": 0,
             "dry-run": 0, "porcelain": 0, "force": 0, "force-with-lease": "?", "force-if-includes": 0,
             "recurse-submodules": 1, "thin": 0, "receive-pack": 1, "exec": 1, "set-upstream": 0, "progress": 0,
             "prune": 0, "verify": 0, "follow-tags": 0, "signed": "?", "atomic": 0, "push-option": 1,
             "ipv4": 0, "ipv6": 0},
    # `git config -h`, plus value/url/comment from newer git (2.45+).
    "config": {"global": 0, "system": 0, "local": 0, "worktree": 0, "file": 1, "blob": 1, "get": 0, "get-all": 0,
               "get-regexp": 0, "get-urlmatch": 0, "replace-all": 0, "add": 0, "unset": 0, "unset-all": 0,
               "rename-section": 0, "remove-section": 0, "list": 0, "fixed-value": 0, "edit": 0, "get-color": 0,
               "get-colorbool": 0, "type": 1, "bool": 0, "int": 0, "bool-or-int": 0, "bool-or-str": 0, "path": 0,
               "expiry-date": 0, "null": 0, "name-only": 0, "includes": 0, "show-origin": 0, "show-scope": 0,
               "default": 1, "comment": 1, "value": 1, "url": 1, "all": 0, "regexp": 0},
}
# Short options: 1 takes a value that may be the next word, "?" takes only the rest of its word.
SHORT = {"commit": {"m": 1, "F": 1, "C": 1, "c": 1, "t": 1, "u": "?", "S": "?"}, "push": {"o": 1},
         "config": {"f": 1, "t": 1}}

def repo_root(cwd):
    # From the event's cwd first: in a worktree, $CLAUDE_PROJECT_DIR still names the main checkout.
    return subprocess.run(["git", "rev-parse", "--show-toplevel"], cwd=cwd, capture_output=True,
                          text=True).stdout.strip() or os.environ.get("CLAUDE_PROJECT_DIR") or cwd

def strip_comments(command):
    """Drop shell comments: a # that starts a word outside quotes, up to the end of its line."""
    out, quote, i = [], None, 0
    while i < len(command):
        c = command[i]
        if quote:
            if c == quote:
                quote = None
            elif c == "\\" and quote == '"':
                out.append(command[i:i + 2])
                i += 2
                continue
        elif c == "\\":
            out.append(command[i:i + 2])
            i += 2
            continue
        elif c in "'\"":
            quote = c
        elif c == "#" and (not out or out[-1][-1] in " \t\n;&|()"):
            while i < len(command) and command[i] != "\n":
                i += 1
            continue
        out.append(c)
        i += 1
    return "".join(out)

def segments(command):
    """Words of each simple command, split on ; && || | ( ) and newlines. Heredoc bodies are data, so drop them."""
    for tag in re.findall(r"<<-?\s*['\"]?(\w+)['\"]?", command):
        command = re.sub(rf"(<<-?\s*['\"]?{tag}['\"]?[^\n]*)\n.*?\n\s*{tag}\s*(?=\n|$)", r"\1\n", command,
                         count=1, flags=re.S)
    # A backslash-newline continues the command, unless the backslash is itself escaped (\\ then newline).
    command = re.sub(r"(?<!\\)((?:\\\\)*)\\\n", r"\1", command)
    lexer = shlex.shlex(strip_comments(command).replace("\n", ";"), posix=True, punctuation_chars=";&|()")
    lexer.whitespace_split = True
    lexer.commenters = ""   # comments are gone already; a # inside a word, as in a#b, is plain text
    try:
        words = list(lexer)
    except ValueError:   # unbalanced quotes, e.g. an apostrophe in a heredoc: fall back to plain words
        words = command.split()
    segs = [[]]
    for w in words:
        segs.append([]) if set(w) <= set(";&|()") else segs[-1].append(w)
    return segs

def env_bypass(seg):
    for w in seg:   # leading assignments, also after `export`, `env` or a shell keyword
        if w == "export" or w in PREFIXES:
            continue
        m = re.match(r"([A-Za-z_]\w*)=", w)
        if not m:
            return False
        if BYPASS_ENV.match(m.group(1).upper()):
            return True
    return False

def program(seg):
    """Index of the command word, past leading assignments and wrappers such as env or sudo, or None."""
    for k, w in enumerate(seg):
        if w not in PREFIXES and not re.match(r"[A-Za-z_]\w*=", w):
            return k
    return None

def long_option(sub, word):
    """(full name, takes a value) for a long option as git would read it; a negated one is no-<name>.
    An unknown or ambiguous spelling, which git rejects, is returned as written."""
    name = word[2:].split("=", 1)[0].lower()
    table = LONG[sub]
    spellings = dict(table)
    spellings.update({"no-" + n: 0 for n in table})
    if name in spellings:
        return name, spellings[name]
    hits = [n for n in spellings if n.startswith(name)]
    return (hits[0], spellings[hits[0]]) if len(hits) == 1 else (name, 0)

def git_call(seg):
    """(subcommand, -c values and any --config-env, subcommand options, positional args) for git commit, push
    or config.
    Options come back in full, as --name or --name=value, whatever abbreviation was typed."""
    k = program(seg)
    if k is None or seg[k] != "git":   # `echo git push -f` is not a push
        return None
    rest, globals_, i = seg[k + 1:], [], 0
    while i < len(rest) and rest[i].startswith("-"):   # global options before the subcommand
        opt = rest[i]
        if opt in GLOBAL_WITH_VALUE:
            i += 1
        value = rest[i] if opt in GLOBAL_WITH_VALUE and i < len(rest) else opt.partition("=")[2]
        if opt == "-c" or opt.startswith("-c") and opt != "-C":   # config set for this call only
            globals_.append(value.lower() if opt == "-c" else opt[2:].lower())
        elif opt.startswith("--config-env"):
            globals_.append("--config-env")
        i += 1
    if i >= len(rest) or rest[i].lower() not in LONG:
        return None
    sub, opts, args, skip, words = rest[i].lower(), [], [], False, iter(rest[i + 1:])
    for w in words:
        if skip:
            skip = False
        elif w in ("--", "--end-of-options"):   # everything after it is a path or a ref
            args.extend(words)
        elif w.startswith("--"):
            name, value = long_option(sub, w)
            opts.append("--" + name + ("=" + w.split("=", 1)[1] if "=" in w else ""))
            skip = value == 1 and "=" not in w
        elif w.startswith("-") and len(w) > 1:
            for j, ch in enumerate(w[1:]):   # a short cluster such as -nm or -uno
                opts.append("-" + ch)
                value = SHORT[sub].get(ch, 0)
                if value:   # the rest of the word is its value; a required one may be the next word
                    skip = value == 1 and j == len(w) - 2
                    break
        else:
            args.append(w)
    return sub, globals_, opts, args

def git_calls(command, subs=("commit", "push")):
    calls = (git_call(seg) for seg in segments(command)) if "git" in command else ()
    return [c for c in calls if c and c[0] in subs]

def config_writes(opts, words):
    """True when a `git config` call changes core.hooksPath (other than to .githooks) or adds an include."""
    names = {o.split("=", 1)[0] for o in opts}
    if words[:1] in (["get"], ["list"]) or names & {"--get", "--get-all", "--get-regexp", "--get-urlmatch",
                                                     "--list", "-l"}:
        return False
    unsetting = words[:1] == ["unset"] or bool(names & {"--unset", "--unset-all"})
    if words[:1] in (["set"], ["unset"], ["rename-section"], ["remove-section"]):   # git 2.46+ subcommands
        names.add("--" + words[0])
        words = words[1:]
    words = [w.lower() for w in words[:1]] + words[1:]
    if names & {"--remove-section", "--rename-section"}:
        return "core" in [w.lower() for w in words[:2]]
    key = words[0] if words else ""
    if key.startswith(("include.", "includeif.")):
        return len(words) > 1 or unsetting
    if key == "core.hookspath":
        return unsetting or len(words) > 1 and words[1] != HOOKS_PATH
    return False

def no_hook_bypass(command):
    if any(config_writes(opts, args) for _, _, opts, args in git_calls(command, ("config",))):
        return (f"Don't change core.hooksPath (or add a config include) from an agent session; the only "
                f"supported value is `git config core.hooksPath {HOOKS_PATH}`.")
    if any(env_bypass(seg) for seg in segments(command)):
        return "Don't set GIT_CONFIG_* or ALLOW_PROTECTED; they switch the repo's git hooks off."
    for sub, globals_, opts, _ in git_calls(command):
        # `git commit -n` is --no-verify; `git push -n` is a dry run.
        if ("--no-verify" in opts or sub == "commit" and "-n" in opts
                or any(g.startswith(("--config-env", "include.", "includeif.")) or "hookspath" in g
                       for g in globals_)):   # an included config file can set core.hooksPath too
            return ("Don't skip git hooks (no --no-verify or -n, core.hooksPath override, or --config-env). "
                    "Fix what the hook reports instead.")

def git_hooks_enabled(command, root):
    if not git_calls(command):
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

def tool_call(event, harness):
    """(shell command or None, edited paths) from whichever harness sent the event."""
    if harness == "antigravity":   # camelCase; arguments under toolCall.args
        args = (event.get("toolCall") or {}).get("args") or {}
        return args.get("CommandLine"), [args["Path"]] if args.get("Path") else []
    name, tool_input = event.get("tool_name") or "", event.get("tool_input") or {}
    if name == "Bash":
        return tool_input.get("command") or "", []
    if name == "apply_patch":   # Codex: paths live in the patch text
        return None, re.findall(r"^\*\*\* (?:(?:Add|Update|Delete) File|Move to): (.+)$",
                                tool_input.get("command") or "", flags=re.M)
    path = tool_input.get("file_path") or tool_input.get("notebook_path")
    return None, [path] if path else []

def check(event, harness):
    if not isinstance(event, dict):
        raise ValueError("hook input is not a JSON object")
    cwd = event.get("cwd") or os.getcwd()
    root = repo_root(cwd)
    command, paths = tool_call(event, harness)
    if command is not None:
        return no_hook_bypass(command) or git_hooks_enabled(command, root)
    return no_protected_edit(paths, cwd, root)

def main(argv):
    harness = argv[argv.index("--harness") + 1] if "--harness" in argv else "claude"
    try:
        error = check(json.load(sys.stdin), harness)
    except Exception as e:   # fail closed: any other exit code lets the tool call run
        error = f"hook: could not check this tool call ({e}); blocking to be safe."
    if harness == "antigravity":   # answers in JSON, not exit codes
        print(json.dumps({"decision": "deny", "reason": error} if error else {"decision": "allow"}))
        return 0
    if error:
        print(error, file=sys.stderr)
        return 2
    return 0

if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
```

`git_hooks_enabled` covers the gap that `core.hooksPath` isn't cloned, so a fresh clone (a new cloud session, say) runs no git hooks. It blocks and names the command rather than changing git config behind the user's back, so the step shows up in the transcript. With a hook manager, the hooks don't run until its install step has run in the clone (`lefthook install`, `pre-commit install --hook-type commit-msg`, husky's `prepare` script); check for the manager's file in `.git/hooks/` instead and name that command.

Hook managers have their own off-switches. Add the repo's to `BYPASS_ENV`: `LEFTHOOK=0` and `LEFTHOOK_EXCLUDE` for lefthook, `HUSKY=0` for husky, and `SKIP=` for the pre-commit framework.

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

`.agents/hooks.json` (Antigravity):

```json
{
  "agent-guard": {
    "PreToolUse": [
      {
        "matcher": "run_command|write_file|edit_file",
        "hooks": [{ "type": "command", "command": "python3 \"$(git rev-parse --show-toplevel)\"/scripts/hooks/agent_guard.py --harness antigravity" }]
      }
    ]
  }
}
```

### Stop hook: don't finish without the checks

Blocks the end of a turn when files changed since the last commit and the check command hasn't passed on them. It lets the agent stop the second time, so it never loops. It runs the check from the repo root, since the agent may have `cd`'d into a subfolder.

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
    cwd = event.get("cwd") if isinstance(event, dict) else None
    top = subprocess.run(["git", "rev-parse", "--show-toplevel"], cwd=cwd, capture_output=True, text=True)
    if top.returncode != 0:
        raise RuntimeError("not inside a git work tree")
    cwd = top.stdout.strip()
    status = subprocess.run(["git", "status", "--porcelain"], cwd=cwd, capture_output=True, text=True)
    if status.returncode != 0:
        raise RuntimeError("git status failed")
    if not status.stdout.strip():
        return None
    res = subprocess.run(CHECK, cwd=cwd, capture_output=True, text=True)
    if res.returncode != 0:
        return (f"`{' '.join(CHECK)}` fails on your uncommitted changes. Fix it, or tell the user why not, "
                f"before finishing.\n{res.stdout[-2000:]}{res.stderr[-2000:]}")

def main(argv):
    antigravity = "--harness" in argv and "antigravity" in argv
    try:
        event = json.load(sys.stdin)
    except ValueError:
        event = {}
    if antigravity and isinstance(event, dict):
        event["stop_hook_active"] = event.get("continuationActive")   # same meaning, different name
    try:
        error = check(event)
    except Exception as e:   # fail closed: exit 1 would let the agent stop unchecked
        error = f"Could not run the checks ({e}). Run `{' '.join(CHECK)}` yourself before finishing."
    if antigravity:
        print(json.dumps({"decision": "continue", "reason": error} if error else {"decision": "stop"}))
        return 0
    if error:
        print(error, file=sys.stderr)
        return 2
    return 0

if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
```

Wire the Stop hook with no matcher. Antigravity's `Stop` entries are flat handlers, not the matcher groups `PreToolUse` uses.

`.claude/settings.json` and `.codex/hooks.json` (same shape):

```json
{
  "hooks": {
    "Stop": [
      { "hooks": [{ "type": "command", "command": "python3 \"$(git rev-parse --show-toplevel)\"/scripts/hooks/stop_check.py" }] }
    ]
  }
}
```

`.agents/hooks.json`:

```json
{
  "stop-check": {
    "Stop": [
      { "type": "command", "command": "python3 \"$(git rev-parse --show-toplevel)\"/scripts/hooks/stop_check.py --harness antigravity" }
    ]
  }
}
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

An escape hatch like `ALLOW_PROTECTED` is for humans. The agent guard blocks any command that sets it (`BYPASS_ENV`), so an agent can't set it for itself.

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

Run these in a scratch clone with `core.hooksPath` already set (`git config core.hooksPath .githooks`); otherwise the guard's hooks-enabled rule blocks the clean controls too.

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
