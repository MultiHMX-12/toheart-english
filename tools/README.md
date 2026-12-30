# Building the translation

These tools build an English version of the original To Heart (Leaf, Windows, 1997): the
scenario, the in-game menus, the Windows menus and dialogs, with a variable-width font, plus
No-CD and CD-audio versions of the program and the installer. **No translated text is
included.** The tools take the Japanese script from your own CD and you write the English.

The repository folder is also the work folder. The game's data, the generated files and your
translation all go next to `tools/`. `.gitignore` keeps them out of git.

## What you need

- Your own To Heart CD (the 1997 release), mounted or copied to a folder, or a copy of the game
  installed from it.
- Programs:
  - Python 3 with `Pillow`, `pefile` and `capstone`.
  - `xdelta3`.
  - `gcc` and `ld` with 32-bit support (`gcc -m32`): the script compiler and the program's code
    patches are built with them.
  - For the installer: `makensis`, `i686-w64-mingw32-gcc`, and _inmm (`_inmm.dll`,
    `_inmmserv.exe`, `_inmmcnf.exe`, `_inmmcnf.ini`) from [cryo.jp](https://cryo.jp/_inmm/).

## Use

```bash
tools/text.sh /path/to/the/CD
```

This checks the CD's files and writes:

| File | Contents |
|---|---|
| `originals/` | `LVNS3SCN.PAK` and `LVNS3DAT.PAK` as they are, and `LVNS3_half.exe`: the CD's program made half-width (`tools/exe/LVNS3_half.xd`), which the build patches. |
| `script/<scene>.txt` | **The script to edit**, one file per scene. |
| `todo.txt` | Paragraphs still without English. |

```bash
tools/build.sh
```

This builds `build/`: `LVNS3.exe` (No-CD, the music through _inmm), `LVNS3_CD.exe` (needs
the CD, plays its audio tracks), `LVNS3SCN.PAK` and `LVNS3DAT.PAK`. Scenes you haven't
translated stay as they are. `TH_GAME=folder python3 tools/install.py` copies the files into an
installed game (backing up what they replace; `--restore` puts it back).

```bash
TH_INMM=folder python3 tools/package.py
```

This builds `out/ToHeart_EN_Patch.exe` (the installer) and `out/ToHeart_EN_Patch.zip` (the
same files, to copy by hand).

## Editing the script

Each paragraph of a scene is one line, `N<TAB>English`, under its Japanese (`#` lines are
comments: the Japanese, who is on screen, the choices). An empty line keeps the Japanese.
- The paragraph's end (`@` wait for a click, `\` end of the page) comes from the original:
  write only the `@` and `|` (pause) codes inside the line.
- The player's names: write Hiroyuki, Fujita and Hiro; the game prints whatever the player
  entered.
- `+` alone merges the paragraph into the one before it.
- Usable characters: A-Z a-z 0-9, space and `( ) ? ! : - . , ' " * % … ♥`. Curly quotes, dashes
  and full-width punctuation are turned into these. Japanese is fine too.
- The lines are wrapped by pixel width at build time.

`python3 tools/jptl.py extract SCENE` prints a scene's Japanese with numbered paragraphs.

## The other translation files

`examples/` holds these with their Japanese and the English left empty. Copy a file to the
repository folder and fill it in; an empty entry keeps the Japanese.

| File | Contents |
|---|---|
| `exe_text_en.txt` | The menus the game draws itself (title, save, album, name entry...): address, English (`tools/exemenu.py`). |
| `rsrc_en.tsv` | The Windows menu bar and dialogs (`menu`) and the window caption and message boxes (`win`). |

`line_fixes.txt` (optional, `SCENE<TAB>old<TAB>new` per line, `*` = every scene) applies plain
replacements to the merged script.

## The font

`tools/font/glyphs.png` holds the patch's Latin letters (24x24 cells; `glyphs.json` says which
font slot each one goes into) and `font_widths.bin` their advances. The build lays them over the
CD's own font. Edit the sheet to change a letter, or build with `--font FONT.ttf` (and `--size`)
to draw the letters from a TTF/OTF instead.

## Other tools

- `tools/knjfont.py`: the KNJ fonts (to and from sheets, previews).
- `tools/lf2.py`: the LF2 images (to and from PNG, back into `LVNS3DAT.PAK`).
- `tools/scndump.py`: the original scenes as TH_Repack script.
- `tools/debugjump.py`: a debug copy of the program with a "Jump to Scene" menu item.

## License

The tools are under the MIT license (LICENSE). `tools/threpack/` is TH_Repack from Her-Saki's
[TH-Repack-Tools](https://github.com/Her-Saki/TH-Repack-Tools) and `tools/headers/` comes from
[toheart-tools](https://github.com/Her-Saki/toheart-tools). The installer carries _inmm
by irori.
