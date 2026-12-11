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
# Environment variables that hand git extra config, such as core.hooksPath. GIT_CONFIG_NOSYSTEM only drops some.
BYPASS_ENV = re.compile(r"GIT_CONFIG(_PARAMETERS|_COUNT|_GLOBAL|_SYSTEM|_KEY_\d+|_VALUE_\d+)?$")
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
        return "Don't set GIT_CONFIG_* on a git command; it can switch the repo's git hooks off."
    for sub, globals_, opts, _ in git_calls(command):
        # `git commit -n` is --no-verify; `git push -n` is a dry run.
        if ("--no-verify" in opts or sub == "commit" and "-n" in opts
                or any(g.startswith(("--config-env", "include.", "includeif.")) or "hookspath" in g
                       for g in globals_)):   # an included config file can set core.hooksPath too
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
        forced = ("-f" in opts or "--force" in opts or "--mirror" in opts   # a mirror push force-updates refs
                  or any(a.startswith("+") for a in args))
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
