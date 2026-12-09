#!/usr/bin/env python3
"""Claude Code PreToolUse hook: run the routing diff before an agent's `git push`.

Exit 2 blocks the Bash call and hands stderr back to the agent; exit 0 lets it run.
"""
import json, os, shlex, subprocess, sys

# Global git options that take their value as the next word, e.g. `git -C dir push`.
GIT_OPTS_WITH_VALUE = {"-C", "-c", "--git-dir", "--work-tree", "--namespace",
                       "--config-env", "--super-prefix", "--attr-source"}
SEPARATORS = {";", "&&", "||", "|", "&", "\n"}

def segments(command):
    """Split a shell command into the argv of each simple command joined by ; && || | &."""
    lex = shlex.shlex(command, posix=True, punctuation_chars=";&|\n")
    lex.whitespace = " \t\r"  # keep unquoted newlines as separators
    lex.whitespace_split = True
    out, cur = [], []
    for tok in lex:
        if tok in SEPARATORS or set(tok) <= set(";&|\n"):
            out.append(cur); cur = []
        else:
            cur.append(tok)
    out.append(cur)
    return [s for s in out if s]

def git_subcommand(argv):
    """The git subcommand of argv, skipping env assignments and global options, or None."""
    i = 0
    while i < len(argv) and "=" in argv[i] and not argv[i].startswith("-"):
        i += 1
    if i >= len(argv) or os.path.basename(argv[i]) != "git":
        return None
    i += 1
    while i < len(argv) and argv[i].startswith("-"):
        i += 2 if argv[i] in GIT_OPTS_WITH_VALUE else 1
    return argv[i] if i < len(argv) else None

def classify(command):
    """'push' for a lone git push, 'mixed' when the call also runs other git commands, else None."""
    try:
        subs = [git_subcommand(s) for s in segments(command)]
    except ValueError:
        # Unbalanced quotes: let it through only if it cannot contain a push.
        return "mixed" if "push" in command else None
    gits = [s for s in subs if s]
    if "push" not in gits:
        return None
    return "push" if gits == ["push"] else "mixed"

def main():
    command = json.load(sys.stdin).get("tool_input", {}).get("command", "")
    kind = classify(command)
    if kind is None:
        return 0
    if kind == "mixed":
        print("Run `git push` as its own command. The routing eval hook checks HEAD before the Bash "
              "call runs, so a commit or other git command in the same call would not be checked.", file=sys.stderr)
        return 2

    root = os.environ.get("CLAUDE_PROJECT_DIR") or os.getcwd()
    res = subprocess.run([sys.executable, "evals/routing/routing_diff.py", "--base", "origin/main", "--head", "HEAD",
                          "--model", os.environ.get("ROUTING_EVAL_MODEL", "sonnet")],
                         cwd=root, capture_output=True, text=True)
    if res.returncode == 0:
        print(res.stdout)
        return 0
    print("Push blocked by the routing eval hook (scripts/routing_eval_hook.py).\n"
          "Fix the regression or add eval prompts for the changed skill under evals/routing/, "
          "record the result in evals/routing/README.md, then push again.\n", file=sys.stderr)
    print(res.stdout + res.stderr, file=sys.stderr)
    return 2

if __name__ == "__main__":
    sys.exit(main())
