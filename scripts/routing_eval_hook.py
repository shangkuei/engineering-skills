#!/usr/bin/env python3
"""Claude Code PreToolUse hook: keep an agent's `git push` going through the pre-push routing eval.

The real check is `.githooks/pre-push`, which git runs with the exact commits being pushed.
This hook enables it in a fresh clone (a new remote environment, say) and blocks a push that
skips it. It is a guard against an agent skipping the eval by habit, not a security boundary.

It matches whole classes of bypass on the lowercased command instead of parsing shell or git
syntax, because git option names, config keys and abbreviations are case- and prefix-flexible:
  --no-v...          --no-verify and its abbreviations
  hookspath          any core.hooksPath override, in any case
  --config-env       config taken from an environment variable
  git_config         GIT_CONFIG_PARAMETERS, GIT_CONFIG_COUNT/KEY_n/VALUE_n, GIT_CONFIG_GLOBAL
Exit 2 blocks the call and shows stderr to the agent.
"""
import json, os, subprocess, sys

HOOKS_PATH = ".githooks"
BYPASS_MARKERS = ("--no-v", "hookspath", "--config-env", "git_config")

def check(command, hooks_path):
    """An error message when this command could push without the routing eval, else None."""
    lowered = command.lower()
    if "push" not in lowered:
        return None
    if any(m in lowered for m in BYPASS_MARKERS):
        return ("Do not skip the routing eval pre-push hook (no --no-verify, hooksPath override or GIT_CONFIG_* "
                "in a push). "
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
    if "push" in command.lower():
        hooks_path = enable_if_unset(root, hooks_path)
    error = check(command, hooks_path)
    if error:
        print(error, file=sys.stderr)
        return 2
    return 0

if __name__ == "__main__":
    sys.exit(main())
