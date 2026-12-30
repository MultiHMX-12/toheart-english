"""Where the tools find things. The repository folder is the work folder:
  originals/   the untouched game files (tools/text.sh: LVNS3SCN.PAK, LVNS3DAT.PAK from the
               disc, LVNS3_half.exe = the disc's LVNS3.EX patched with tools/exe/LVNS3_half.xd)
  script/      the translation: one file per scene (jptl.py)
  build/       everything the build makes
TH_GAME is an installed copy of the game (install.py, debugjump.py, package.py)."""
import os

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
ORIGINALS = os.path.join(ROOT, 'originals')
ORIG_SCN = os.path.join(ORIGINALS, 'LVNS3SCN.PAK')
ORIG_DAT = os.path.join(ORIGINALS, 'LVNS3DAT.PAK')
HALF_EXE = os.path.join(ORIGINALS, 'LVNS3_half.exe')
SCRIPT = os.path.join(ROOT, 'script')
BUILD = os.path.join(ROOT, 'build')
WORK = os.path.join(BUILD, 'script')
FONTTABLE_H = os.path.join(HERE, 'headers', 'fonttable.h')
OPCODES_H = os.path.join(HERE, 'headers', 'opcodes.h')
REPACK_C = os.path.join(HERE, 'threpack', 'main_modded.c')
REPACK_TABLE = os.path.join(HERE, 'threpack', 'TABLE.TABLE')
FONT_DIR = os.path.join(HERE, 'font')
EXE_TEXT = os.path.join(ROOT, 'exe_text_en.txt')
RSRC_TEXT = os.path.join(ROOT, 'rsrc_en.tsv')
GAME = os.environ.get('TH_GAME') or os.path.join(ROOT, 'game')
