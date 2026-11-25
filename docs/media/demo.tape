# Offline demo of the 3dp toolkit: no printer, no real config, no secrets.
# Render from the repo root:  vhs docs/media/demo.tape   (output: docs/media/demo.gif)
Output docs/media/demo.gif
Set Shell "bash"
Set FontSize 16
Set Width 1100
Set Height 520
Set TypingSpeed 40ms
Set Theme "Catppuccin Mocha"

# Hidden setup: temp demo home with a fake template, two 20 mm boxes, and a `3dp` wrapper.
Hide
Type `export D=$(mktemp -d) PRINT3D_HOME=$(mktemp -d)/home && R=$PWD` Enter
Type `uv run --project toolkit python docs/media/demo_setup.py $D >/dev/null` Enter
Type `mkdir $D/bin && printf '#!/bin/sh\nexec uv run --project "%s/toolkit" 3dp "$@"\n' "$R" > $D/bin/3dp && chmod +x $D/bin/3dp` Enter
Type `export PATH=$D/bin:$PATH && cd $D && clear` Enter
Show

Type "3dp init demo --title 'Two-colour box'" Enter
Sleep 2s
Type "3dp inspect body.stl" Enter
Sleep 3s
Type '3dp project --part body.stl:Body:1 --part lid.stl:Lid:2 --colour "#FFFFFF" --colour "#FF0000" -o demo/print/box.3mf' Enter
Sleep 4s
Type "ls demo demo/print" Enter
Sleep 4s
