#!/usr/bin/env python3
"""Claude Code PreToolUse hook: keep an agent's `git push` going through the pre-push routing eval.

The real check is `.githooks/pre-push`, which git runs with the exact commits being pushed.
This hook only blocks the ways an agent could skip it: a push while the hook is not enabled,
or a push with --no-verify or a core.hooksPath override. It matches substrings on purpose,
so it never has to parse shell or git syntax. Exit 2 blocks the call and shows stderr to the agent.
"""
import json, os, subprocess, sys

HOOKS_PATH = ".githooks"
BYPASS_MARKERS = ("--no-verify", "hooksPath")

def check(command, hooks_path):
    """An error message when this command could push without the routing eval, else None."""
    if "push" not in command:
        return None
    if any(m in command for m in BYPASS_MARKERS):
        return ("Do not skip the routing eval pre-push hook (no --no-verify or core.hooksPath override). "
                "If it blocks the push, fix what its report says.")
    if hooks_path != HOOKS_PATH:
        return (f"The routing eval pre-push hook is not enabled in this clone. "
                f"Run `git config core.hooksPath {HOOKS_PATH}` once, then push again.")
    return None

def main():
    command = json.load(sys.stdin).get("tool_input", {}).get("command", "")
    root = os.environ.get("CLAUDE_PROJECT_DIR") or os.getcwd()
    hooks_path = subprocess.run(["git", "config", "--get", "core.hooksPath"], cwd=root,
                                capture_output=True, text=True).stdout.strip()
    error = check(command, hooks_path)
    if error:
        print(error, file=sys.stderr)
        return 2
    return 0

if __name__ == "__main__":
    sys.exit(main())
