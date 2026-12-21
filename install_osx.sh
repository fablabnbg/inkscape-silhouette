#!/bin/bash

VENV="$HOME/.local/share/venvs/inkscape"

INK_PY=$(\
      find /Applications/Inkscape.app \
      -type f \
      -path "*/Python.framework/Versions/*/bin/python3*" \
      -not -path "*/Python.framework/Versions/*/bin/python3*-*" \
      | sort -V | tail -n1 \
  )

if [ -x "$INK_PY" ]; then
    echo "Using Inkscape Python: $INK_PY"
else
    echo "Could not find Inkscape Python. Got: '$INK_PY'"
    echo "Bailing out."
    exit -1
fi

./install_osx_stage2.py "$INK_PY"
