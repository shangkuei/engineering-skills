#!/usr/bin/env python3
"""Claude Code PreToolUse hook: run the routing diff before an agent's `git push`.

Exit 2 blocks the Bash call and hands stderr back to the agent; exit 0 lets it run.
This guards against forgetting the eval, not against deliberate evasion.
"""
import json, os, shlex, subprocess, sys

# Global git options that take their value as the next word, e.g. `git -C dir push`.
GIT_OPTS_WITH_VALUE = {"-C", "-c", "--git-dir", "--work-tree", "--namespace",
                       "--config-env", "--super-prefix", "--attr-source"}
# `git push` options that take their value as the next word.
PUSH_OPTS_WITH_VALUE = {"-o", "--push-option", "--repo", "--receive-pack", "--exec"}
# Push modes that send more than the refspecs name; ask for one branch at a time instead.
PUSH_ALL_OPTS = {"--all", "--branches", "--mirror", "--tags"}
# Words that can precede a command inside a group or compound statement.
PREFIX_WORDS = {"{", "}", "!", "time", "exec", "then", "do", "else", "elif", "if", "while", "until"}
OPERATOR_CHARS = ";&|()\n"

def segments(command):
    """Split a shell command into the argv of each simple command, splitting on ; && || | & ( ) and newlines."""
    lex = shlex.shlex(command, posix=True, punctuation_chars=OPERATOR_CHARS)
    lex.whitespace = " \t\r"  # keep unquoted newlines as separators
    lex.whitespace_split = True
    out, cur = [], []
    for tok in lex:
        if set(tok) <= set(OPERATOR_CHARS):
            out.append(cur); cur = []
        else:
            cur.append(tok)
    out.append(cur)
    return [s for s in out if s]

def git_args(argv):
    """(subcommand, its args) when argv runs git, else None. Skips env assignments and global options."""
    i = 0
    while i < len(argv) and (argv[i] in PREFIX_WORDS or ("=" in argv[i] and not argv[i].startswith("-"))):
        i += 1
    if i >= len(argv) or os.path.basename(argv[i]) != "git":
        return None
    i += 1
    while i < len(argv) and argv[i].startswith("-"):
        i += 2 if argv[i] in GIT_OPTS_WITH_VALUE else 1
    return (argv[i], argv[i + 1:]) if i < len(argv) else None

def classify(command):
    """('push', push args) for a lone git push, ('mixed', None) when the call also runs other git commands, else None."""
    try:
        gits = [g for g in (git_args(s) for s in segments(command)) if g]
    except ValueError:
        # Unbalanced quotes: block anything that might push rather than guess.
        return ("mixed", None) if "push" in command else None
    pushes = [args for sub, args in gits if sub == "push"]
    if not pushes:
        return None
    return ("push", pushes[0]) if len(gits) == 1 else ("mixed", None)

def push_sources(args):
    """Local revisions a push sends: HEAD when no refspec is given. None when the push sends everything."""
    positional, i = [], 0
    while i < len(args):
        a = args[i]
        if a in PUSH_ALL_OPTS:
            return None
        if a == "--":
            positional += args[i + 1:]
            break
        if a.startswith("-"):
            i += 2 if a in PUSH_OPTS_WITH_VALUE else 1
            continue
        positional.append(a)
        i += 1
    refspecs = positional[1:]  # the first positional is the remote
    if not refspecs:
        return ["HEAD"]
    sources = [r.lstrip("+").split(":", 1)[0] for r in refspecs]
    return [s for s in sources if s]  # an empty source (":branch") deletes and sends nothing

def resolve(rev, root):
    res = subprocess.run(["git", "rev-parse", "--verify", "--quiet", f"{rev}^{{commit}}"],
                         cwd=root, capture_output=True, text=True)
    return res.stdout.strip() if res.returncode == 0 else None

def block(message):
    print(message, file=sys.stderr)
    return 2

def main():
    command = json.load(sys.stdin).get("tool_input", {}).get("command", "")
    found = classify(command)
    if found is None:
        return 0
    kind, args = found
    if kind == "mixed":
        return block("Run `git push` as its own command. The routing eval hook checks before the Bash call "
                     "runs, so a commit or other git command in the same call would not be checked.")

    root = os.environ.get("CLAUDE_PROJECT_DIR") or os.getcwd()
    sources = push_sources(args)
    if sources is None:
        return block("Push one branch at a time (no --all, --mirror or --tags) so the routing eval hook knows what to check.")
    for src in sources:
        rev = resolve(src, root)
        if rev is None:
            return block(f"The routing eval hook could not resolve `{src}` to a local commit. "
                         "Push a local branch or commit by name.")
        res = subprocess.run([sys.executable, "evals/routing/routing_diff.py", "--base", "origin/main", "--head", rev,
                              "--model", os.environ.get("ROUTING_EVAL_MODEL", "sonnet")],
                             cwd=root, capture_output=True, text=True)
        if res.returncode != 0:
            return block(f"Push blocked by the routing eval hook (scripts/routing_eval_hook.py) for `{src}`.\n"
                         "Fix the regression or add eval prompts for the changed skill under evals/routing/, "
                         "commit them, record the result in evals/routing/README.md, then push again.\n\n"
                         + res.stdout + res.stderr)
        print(res.stdout)
    return 0

if __name__ == "__main__":
    sys.exit(main())
