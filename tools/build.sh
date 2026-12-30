#!/usr/bin/env bash
# usage: tools/build.sh [build.py options]
#   The English game files in build/ (tools/build.py: LVNS3.exe without the CD check, LVNS3_CD.exe,
#   LVNS3SCN.PAK, LVNS3DAT.PAK), from originals/ (tools/text.sh) and your script/, exe_text_en.txt
#   and rsrc_en.tsv. Then todo.txt. TH_GAME=folder tools/install.py copies them into a game.
# Needs python3 with Pillow, and gcc with 32-bit support (-m32) and ld.
set -euo pipefail
T="$(cd "$(dirname "$0")" && pwd)"
W="$(dirname "$T")"
python3 "$T/build.py" "$@"
python3 "$T/jptl.py" todo "$W/script" --out "$W/todo.txt"
