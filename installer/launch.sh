#!/usr/bin/env bash
# Start _inmmserv.exe before the game or else there seems to be some race  condition
cd "$(dirname "$(readlink -f "$0")")" || exit 1
[ -f _inmm_sound.reg ] && wine regedit /S _inmm_sound.reg
(wine _inmmserv.exe &)
sleep 3
wine LVNS3.exe "$@"
