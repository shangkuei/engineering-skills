#!/usr/bin/env bash
# Fail when copies of a shared reference have drifted apart.
# Each skill that uses one carries its own copy under references/shared/, so a
# workflow skill's references work when it is installed alone; this keeps the
# copies identical.
set -euo pipefail

root="$(cd "$(dirname "$0")/.." && pwd)"
status=0

while IFS= read -r name; do
  copies=()
  while IFS= read -r f; do copies+=("$f"); done < <(find "$root/skills" -path "*/references/shared/$name" -type f | sort)
  first="${copies[0]}"
  for f in "${copies[@]:1}"; do
    if ! cmp -s "$first" "$f"; then
      echo "drift: ${f#"$root"/} differs from ${first#"$root"/}"
      status=1
    fi
  done
done < <(find "$root/skills" -path '*/references/shared/*' -type f -exec basename {} \; | sort -u)

[ "$status" -eq 0 ] && echo "shared references: all copies identical"
exit "$status"
