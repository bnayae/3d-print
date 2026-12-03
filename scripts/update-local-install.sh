#!/usr/bin/env bash
# Keep this machine's user-level install of the 3d-print plugin in step with the repo.
# Run after every feature commit. If plugin.json's version is already installed, the patch
# version is bumped and committed first (Claude Code only refreshes on a version change).
# The install stays disabled at user scope; it is enabled only in the projects folder and each
# project in it (their .claude/settings.json, written by `3dp env --projects`).
set -euo pipefail
cd "$(dirname "$0")/.."
manifest=.claude-plugin/plugin.json
want=$(python3 -c 'import json;print(json.load(open(".claude-plugin/plugin.json"))["version"])')
have=$(claude plugin list 2>/dev/null | awk '/3d-print@3d-print/{f=1} f&&/Version:/{print $2; exit}')
if ! claude plugin marketplace list 2>/dev/null | grep -q "3d-print"; then
  claude plugin marketplace add "$PWD"
fi
scope_to_projects() {
  claude plugin disable 3d-print@3d-print --scope user >/dev/null 2>&1 || true
  uv run --quiet --project toolkit 3dp env --projects \
    | python3 -c 'import json,sys; o=json.load(sys.stdin)["outputs"]; print("Enabled in the projects folder and", len(o.get("projects", [])), "projects:"); [print("  " + p) for p in o.get("projects", [])]; [print("  skipped " + s["path"] + ": " + s["reason"]) for s in o.get("skipped", [])]'
}
if [ -z "$have" ]; then
  claude plugin validate . && claude plugin install 3d-print@3d-print --scope user
  scope_to_projects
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
scope_to_projects
echo "Installed 3d-print $want (user scope, disabled; on in the projects folder). Restart Claude to load it."
