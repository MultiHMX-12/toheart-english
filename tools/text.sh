#!/usr/bin/env bash
# usage: tools/text.sh DISC
#   DISC is the 1997 To Heart CD (mounted, or its files copied to a folder) or an installed copy
#   of it: LVNS3.EX (on the disc; LVNS3.EXE once installed), LVNS3SCN.PAK, LVNS3DAT.PAK.
#   Writes, next to tools/:
#     originals/   LVNS3SCN.PAK and LVNS3DAT.PAK as they are, and LVNS3_half.exe: the game's
#                  program made half-width (tools/exe/LVNS3_half.xd), which the build patches
#     script/      one file per scene to translate (tools/jptl.py dump; files already there are kept)
#     todo.txt     paragraphs still without English
# Needs python3 with Pillow, and xdelta3.
set -euo pipefail
T="$(cd "$(dirname "$0")" && pwd)"
W="$(dirname "$T")"
D="$(realpath "${1:?usage: tools/text.sh DISC}")"
pick() { for n in "$@"; do f=$(find "$D" -maxdepth 1 -iname "$n" | head -n 1); [[ -n "$f" ]] && { echo "$f"; return; }; done; }
EXE=$(pick LVNS3.EX LVNS3.EXE); SCN=$(pick LVNS3SCN.PAK); DAT=$(pick LVNS3DAT.PAK)
[[ -n "$EXE" && -n "$SCN" && -n "$DAT" ]] || { echo "$D: LVNS3.EX(E), LVNS3SCN.PAK or LVNS3DAT.PAK not found"; exit 1; }
check() { [[ "$(md5sum < "$1" | cut -c1-32)" == "$2" ]] || { echo "$1 is not the 1997 disc's (another version, or already patched)"; exit 1; }; }
check "$EXE" d2a026b28a9af3f80768aa6088c5e96b
check "$SCN" 1afc3507baf5d4e90284218a29b80a4f
check "$DAT" 268ec5e6e67404756a156875038f87ae
mkdir -p "$W/originals"
cp "$SCN" "$W/originals/LVNS3SCN.PAK"
cp "$DAT" "$W/originals/LVNS3DAT.PAK"
xdelta3 -d -f -s "$EXE" "$T/exe/LVNS3_half.xd" "$W/originals/LVNS3_half.exe"
check "$W/originals/LVNS3_half.exe" 3ab9ecbf39a9bfcc35bdda406e3e4af5
echo "== originals/ ready"
python3 "$T/jptl.py" dump "$W/script"
python3 "$T/jptl.py" todo "$W/script" --out "$W/todo.txt"
