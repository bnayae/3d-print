#!/usr/bin/env bash
# Keep this machine's user-level install of the 3d-print plugin in step with the repo.
# Run after every feature commit. If plugin.json's version is already installed, the patch
# version is bumped and committed first (Claude Code only refreshes on a version change).
set -euo pipefail
cd "$(dirname "$0")/.."
manifest=.claude-plugin/plugin.json
want=$(python3 -c 'import json;print(json.load(open(".claude-plugin/plugin.json"))["version"])')
have=$(claude plugin list 2>/dev/null | awk '/3d-print@3d-print/{f=1} f&&/Version:/{print $2; exit}')
if ! claude plugin marketplace list 2>/dev/null | grep -q "3d-print"; then
  claude plugin marketplace add "$PWD"
fi
if [ -z "$have" ]; then
  claude plugin validate . && claude plugin install 3d-print@3d-print --scope user
  exit 0
fi
if [ "$want" = "$have" ]; then
  if [ -n "$(git status --porcelain)" ]; then
    echo "Commit your changes first; the install takes the committed tree." >&2; exit 1
  fi
  want=$(python3 - <<'PY'
import json
p = ".claude-plugin/plugin.json"; m = json.load(open(p))
a, b, c = (int(x) for x in m["version"].split("."))
m["version"] = f"{a}.{b}.{c + 1}"
open(p, "w").write(json.dumps(m, indent=2, ensure_ascii=False) + "\n")
print(m["version"])
PY
)
  git commit -q -m "chore: plugin $want" -- "$manifest"
fi
claude plugin validate .
claude plugin marketplace update 3d-print
claude plugin update 3d-print@3d-print --scope user
echo "Installed 3d-print $want (user scope). Restart Claude to load it."
