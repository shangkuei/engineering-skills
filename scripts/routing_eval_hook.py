#!/usr/bin/env python3
"""Claude Code PreToolUse hook: keep an agent's `git push` going through the pre-push routing eval.

The real check is `.githooks/pre-push`, which git runs with the exact commits being pushed.
This hook enables it in a fresh clone (a new remote environment, say) and blocks the ways an
agent could skip it: --no-verify, a core.hooksPath override, or hooksPath set to something else. It matches substrings on purpose,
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
        return (f"core.hooksPath is `{hooks_path}`, so the routing eval pre-push hook will not run. "
                f"Ask the user before changing it to `{HOOKS_PATH}`.")
    return None

def enable_if_unset(root, hooks_path):
    """Turn the pre-push hook on in a clone that has no hooksPath yet; never override one that is set."""
    if hooks_path:
        return hooks_path
    subprocess.run(["git", "config", "core.hooksPath", HOOKS_PATH], cwd=root, check=True)
    print(f"Enabled the routing eval pre-push hook (git config core.hooksPath {HOOKS_PATH}).", file=sys.stderr)
    return HOOKS_PATH

def main():
    command = json.load(sys.stdin).get("tool_input", {}).get("command", "")
    root = os.environ.get("CLAUDE_PROJECT_DIR") or os.getcwd()
    hooks_path = subprocess.run(["git", "config", "--get", "core.hooksPath"], cwd=root,
                                capture_output=True, text=True).stdout.strip()
    if "push" in command:
        hooks_path = enable_if_unset(root, hooks_path)
    error = check(command, hooks_path)
    if error:
        print(error, file=sys.stderr)
        return 2
    return 0

if __name__ == "__main__":
    sys.exit(main())
