#!/usr/bin/env bash
# Install or update the 3d-print plugin in one folder, the native way. The plugin is never
# installed for the user: `claude plugin install --scope project` run in the folder writes its
# .claude/settings.json, so Claude sessions started there (VS Code, terminal) load it. Claude reads
# that file only in the start folder, never in a parent, so each folder needs its own.
# Usage: install-here.sh [--update] [--source <path or owner/repo>] [folder]
#   folder     default: the current folder; created when missing
#   --update   also pull the newest version (marketplace refresh, then update in this folder)
#   --source   where the 3d-print marketplace lives, when Claude doesn't know it yet
# Ends by starting a fresh Claude session there and reading whether the plugin loaded.
# Exit codes: 0 loaded, 2 installed but not loading, 3 turned off here on purpose,
#             4 marketplace unknown (pass --source), 1 other error.
set -euo pipefail
PLUGIN=3d-print@3d-print
update=0 source="" target=""
while [ $# -gt 0 ]; do
  case "$1" in
    --update) update=1 ;;
    --source) source=${2:?--source needs a path or owner/repo}; shift ;;
    *) target=$1 ;;
  esac
  shift
done
target=${target:-$PWD}
mkdir -p "$target"
cd "$target"
target=$(pwd -P)

if ! command claude plugin marketplace list 2>/dev/null | grep -q "3d-print"; then
  if [ -z "$source" ]; then
    echo "Marketplace unknown: rerun with --source <the 3d-print repo folder, or its GitHub owner/repo>." >&2
    exit 4
  fi
  command claude plugin marketplace add "$source" >/dev/null
  echo "Marketplace added: $source"
fi

state=$(python3 -c '
import json, sys
try: d = json.load(open(".claude/settings.json"))
except (OSError, ValueError): d = {}
print({True: "on", False: "off"}.get((d.get("enabledPlugins") or {}).get(sys.argv[1]), "unset"))' "$PLUGIN")
if [ "$state" = off ]; then
  echo "Turned off here on purpose: $target/.claude/settings.json has $PLUGIN false. Left as is."
  exit 3
fi

# Is there an install record for this folder? (A folder can be on through its settings alone.)
recorded=$(python3 -c '
import json, os, sys
try: rows = json.load(open(os.path.expanduser("~/.claude/plugins/installed_plugins.json")))["plugins"].get(sys.argv[1], [])
except (OSError, ValueError, KeyError): rows = []
print("yes" if any(r.get("scope") == "project" and r.get("projectPath") == sys.argv[2] for r in rows) else "no")' "$PLUGIN" "$target")

if [ "$update" = 1 ]; then
  command claude plugin marketplace update 3d-print >/dev/null
fi
if [ "$recorded" = no ]; then
  command claude plugin install "$PLUGIN" --scope project >/dev/null
  echo "Installed for this folder: $target/.claude/settings.json"
elif [ "$update" = 1 ]; then
  command claude plugin update "$PLUGIN" --scope project | tail -1
else
  echo "Already installed for this folder."
fi
python3 -c '
import json, os, sys
try: rows = json.load(open(os.path.expanduser("~/.claude/plugins/installed_plugins.json")))["plugins"].get(sys.argv[1], [])
except (OSError, ValueError, KeyError): rows = []
v = [r.get("version") for r in rows if r.get("scope") == "project" and r.get("projectPath") == sys.argv[2]]
print("Version here:", v[0] if v else "unknown")' "$PLUGIN" "$target"

# A fresh session, without this session's CLAUDE_* variables, reads the folder like a new VS Code window.
loaded=$(env -i HOME="$HOME" PATH="$PATH" USER="$USER" "$(command -v claude)" -p ok \
    --output-format stream-json --verbose --max-turns 1 2>/dev/null | python3 -c '
import json, sys
for line in sys.stdin:
    try: d = json.loads(line)
    except ValueError: continue
    if d.get("subtype") == "init":
        print("yes" if any(p.get("name") == "3d-print" for p in d.get("plugins", [])) else "no"); break
else:
    print("unknown")' || true)
echo "Plugin loads in a new session there: ${loaded:-unknown}"
[ "$loaded" = no ] && exit 2
exit 0
