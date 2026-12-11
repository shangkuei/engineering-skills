#!/usr/bin/env python3
"""Agent PreToolUse guard for the rules in AGENTS.md that a script can decide (see "Enforced rules").

Wired for Claude Code (.claude/settings.json), Codex (.codex/hooks.json) and Antigravity
(.agents/hooks.json, which passes --harness antigravity). It checks shell commands only:
  - git hooks stay on: no --no-verify or `commit -n`, no core.hooksPath override, no
    --config-env or GIT_CONFIG_*, and core.hooksPath must be .githooks before a commit or push
  - a force push names the old head: --force-with-lease=<branch>:<old-head>, never -f or --force
  - a PR merge goes through the pinned API call: sha=<head> and merge_method=squash, never `gh pr merge`

It is a guard against habit, not a security boundary. Options are matched where git and gh read
them, so a commit message or branch name that mentions a bypass passes. Any error blocks.
Claude Code and Codex: exit 2 blocks and shows stderr to the agent. Antigravity: a JSON decision.
"""
import json, os, re, shlex, subprocess, sys

HOOKS_PATH = ".githooks"
NO_VERIFY = ("--no-veri", "--no-verif", "--no-verify")    # shortest unambiguous abbreviation up
# Environment variables that hand git extra config, such as core.hooksPath. GIT_CONFIG_NOSYSTEM only drops some.
BYPASS_ENV = re.compile(r"GIT_CONFIG(_PARAMETERS|_COUNT|_GLOBAL|_SYSTEM|_KEY_\d+|_VALUE_\d+)?$")
PREFIXES = ("sudo", "command", "env", "exec", "time", "nohup")   # words that may come before git
COMMIT_SHORT_WITH_VALUE = set("mFCct")                    # -m msg, -F file, -t file: value may be the next word
COMMIT_SHORT_OPTIONAL = set("uS")                         # -uno, -S<key>: value only when attached
LONG_WITH_VALUE = ("--message", "--file", "--template", "--reuse-message", "--reedit-message", "--author",
                   "--date", "--fixup", "--squash", "--trailer", "--cleanup",
                   "--pathspec-from-file", "--repo", "--push-option", "--receive-pack", "--exec")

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
    for w in seg:   # leading assignments, also after `export` or `env`
        if w in ("export", "env"):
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

def git_call(seg):
    """(subcommand, global options and -c values, subcommand options, positional args) for git commit or push."""
    k = program(seg)
    if k is None or seg[k] != "git":   # `echo git push -f` is not a push
        return None
    rest, globals_, i = seg[k + 1:], [], 0
    while i < len(rest) and rest[i].startswith("-"):   # global options before the subcommand
        globals_.append(rest[i].lower())
        if rest[i] in ("-c", "-C", "--config-env"):
            i += 1
            globals_.append(rest[i].lower() if i < len(rest) else "")
        i += 1
    if i >= len(rest) or rest[i].lower() not in ("commit", "push"):
        return None
    sub, opts, args, skip = rest[i].lower(), [], [], False
    for w in rest[i + 1:]:
        if skip:
            skip = False
        elif w.startswith("--"):
            opts.append(w.lower())
            skip = "=" not in w and w.lower() in LONG_WITH_VALUE
        elif w.startswith("-") and len(w) > 1:
            for j, ch in enumerate(w[1:]):   # a short cluster such as -nm or -uno
                opts.append("-" + ch)
                if sub == "commit" and ch in COMMIT_SHORT_WITH_VALUE or sub == "push" and ch == "o":
                    skip = j == len(w) - 2   # value in the next word when nothing follows the letter
                    break
                if sub == "commit" and ch in COMMIT_SHORT_OPTIONAL:
                    break   # the rest of the word is its value; a bare -u or -S takes nothing from the next word
        else:
            args.append(w)
    return sub, globals_, opts, args

def git_calls(command):
    return [c for c in (git_call(seg) for seg in segments(command)) if c] if "git" in command else []

def no_hook_bypass(command):
    if any(env_bypass(seg) for seg in segments(command)):
        return "Don't set GIT_CONFIG_* on a git command; it can switch the repo's git hooks off."
    for sub, globals_, opts, _ in git_calls(command):
        # `git commit -n` is --no-verify; `git push -n` is a dry run.
        if (any(o.split("=")[0] in NO_VERIFY for o in opts) or sub == "commit" and "-n" in opts
                or any(g.startswith("--config-env") or "hookspath" in g for g in globals_)):
            return ("Don't skip the git hooks (no --no-verify or -n, core.hooksPath override, or --config-env). "
                    "Fix what the hook reports instead.")

def git_hooks_enabled(command, root):
    if not git_calls(command):
        return None
    hooks_path = subprocess.run(["git", "config", "--get", "core.hooksPath"], cwd=root,
                                capture_output=True, text=True).stdout.strip()
    if not hooks_path:   # git config isn't cloned, so a fresh clone starts with no hooks path set
        return (f"The repo's git hooks are off in this clone. Run `git config core.hooksPath {HOOKS_PATH}`, "
                "then retry.")
    if hooks_path != HOOKS_PATH:
        return (f"core.hooksPath is `{hooks_path}`, so the repo's git hooks don't run. "
                f"Ask the user before changing it to `{HOOKS_PATH}`.")

def force_push_with_lease(command):
    for sub, _, opts, args in git_calls(command):
        if sub != "push":
            continue
        forced = "-f" in opts or "--force" in opts or any(a.startswith("+") for a in args)
        bare_lease = any(o == "--force-with-lease" or o.startswith("--force-with-lease=") and ":" not in o
                         for o in opts)
        if forced or bare_lease:
            return ("Force-push only to rebase onto main, with `git push --force-with-lease=<branch>:<old-head>`, "
                    "where <old-head> is the PR's pushed head you recorded before the rebase (AGENTS.md, "
                    "Keeping open PRs current).")

def pinned_merge(command):
    for seg in segments(command):
        k = program(seg)   # past `env`, `GH_REPO=...` and the like
        seg = seg[k:] if k is not None else []
        if seg[:3] == ["gh", "pr", "merge"]:
            return ("Merge with the pinned API call instead: `gh api -X PUT repos/<owner>/<repo>/pulls/<n>/merge "
                    "-f sha=<head-sha> -f merge_method=squash` (AGENTS.md, Merging).")
        method = next((seg[k + 1] for k, w in enumerate(seg[:-1]) if w in ("-X", "--method")), "")
        method = method or next((w.split("=", 1)[1] if "=" in w else w[2:] for w in seg
                                 if w.startswith(("--method=", "-X")) and w != "-X"), "")
        if (seg[:2] == ["gh", "api"] and method.upper() == "PUT"
                and any(re.search(r"pulls/\d+/merge$", w) for w in seg)):
            fields = [seg[k + 1] for k, w in enumerate(seg[:-1]) if w in ("-f", "-F", "--field", "--raw-field")]
            fields += [w.split("=", 1)[1] for w in seg if w.startswith(("--field=", "--raw-field="))]
            if not any(f.startswith("sha=") and len(f) > 4 for f in fields) or "merge_method=squash" not in fields:
                return ("Pin the merge to the head you checked and squash it: add `-f sha=<head-sha> "
                        "-f merge_method=squash` (AGENTS.md, Merging).")

RULES = (no_hook_bypass, force_push_with_lease, pinned_merge)

def shell_command(event, harness):
    """The shell command in a tool call, or None when the call is not a shell command."""
    if harness == "antigravity":   # camelCase input; run_command keeps its command in CommandLine
        return ((event.get("toolCall") or {}).get("args") or {}).get("CommandLine")
    if event.get("tool_name") == "Bash":   # Claude Code and Codex
        return (event.get("tool_input") or {}).get("command") or ""
    return None

def check(event, harness):
    if not isinstance(event, dict):
        raise ValueError("hook input is not a JSON object")
    command = shell_command(event, harness)
    if command is None:
        return None
    cwd = event.get("cwd") or os.getcwd()
    root = subprocess.run(["git", "rev-parse", "--show-toplevel"], cwd=cwd, capture_output=True,
                          text=True).stdout.strip() or os.environ.get("CLAUDE_PROJECT_DIR") or cwd
    for rule in RULES:
        error = rule(command)
        if error:
            return error
    return git_hooks_enabled(command, root)

def main(argv):
    harness = argv[argv.index("--harness") + 1] if "--harness" in argv else "claude"
    try:
        error = check(json.load(sys.stdin), harness)
    except Exception as e:   # fail closed: any other exit code lets the tool call run
        error = f"agent_guard: could not check this tool call ({e}); blocking to be safe."
    if harness == "antigravity":
        print(json.dumps({"decision": "deny", "reason": error} if error else {"decision": "allow"}))
        return 0
    if error:
        print(error, file=sys.stderr)
        return 2
    return 0

if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
