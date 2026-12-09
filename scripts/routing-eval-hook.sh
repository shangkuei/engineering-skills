#!/usr/bin/env bash
# Claude Code PreToolUse hook: before an agent runs `git push`, compare skill
# routing on origin/main vs HEAD for every skill whose trigger changed.
# Exit 2 blocks the push and hands the report back to the agent.
set -euo pipefail

input="$(cat)"
command="$(printf '%s' "$input" | python3 -c 'import json,sys; print(json.load(sys.stdin).get("tool_input",{}).get("command",""))')"

# Only gate pushes; every other Bash call passes straight through.
if ! printf '%s' "$command" | grep -Eq '(^|[;&|[:space:]])git([[:space:]]+-[^[:space:]]+)*[[:space:]]+push([[:space:]]|$)'; then
  exit 0
fi

cd "${CLAUDE_PROJECT_DIR:-$(git rev-parse --show-toplevel)}"
if report="$(python3 evals/routing/routing_diff.py --base origin/main --head HEAD --model "${ROUTING_EVAL_MODEL:-sonnet}" 2>&1)"; then
  printf '%s\n' "$report"
  exit 0
fi

{
  echo "Push blocked by the routing eval hook (scripts/routing-eval-hook.sh)."
  echo "Fix the regression or add eval prompts for the changed skill under evals/routing/, record the result in evals/routing/README.md, then push again."
  echo
  printf '%s\n' "$report"
} >&2
exit 2
