"""install.py - copy a finished build into the game folder (with backups).

  TH_GAME=folder python install.py            # build/ -> the game folder
  python install.py --restore  # put back the files saved by the last install

Installs:  build/LVNS3.exe      -> TH_GAME/LVNS3.EXE
           build/LVNS3SCN.PAK   -> TH_GAME/LVNS3SCN.PAK
           build/LVNS3DAT.PAK   -> TH_GAME/LVNS3DAT.PAK   (font 0 = "Leaf original" = our font)
Replaced files are first copied to TH_GAME/_backup_<date>/. Save files are never touched.
Run LVNS3.EXE from inside TH_GAME/ (saves go to the folder the game is started from).
No font slot files (LVNS3_01..07.KNJ) and no MKFONT.EXE: the English exe has no "Change Font"
and no first-run font maker (nocd.py), and with a FontNo whose slot file is missing the game
falls back to font 0 by itself.
"""
import argparse, datetime, glob, os, re, shutil, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import paths
ROOT = paths.ROOT
BUILD, GAME = paths.BUILD, paths.GAME
FILES = [('LVNS3.exe', 'LVNS3.EXE'), ('LVNS3SCN.PAK', 'LVNS3SCN.PAK'), ('LVNS3DAT.PAK', 'LVNS3DAT.PAK')]
NOT_RESTORED = re.compile(r'LVNS3_0[1-7]\.KNJ$', re.I)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--restore', action='store_true')
    a = ap.parse_args()
    if a.restore:
        baks = sorted(glob.glob(os.path.join(GAME, '_backup_*')))
        if not baks:
            sys.exit('no backup found')
        for f in os.listdir(baks[-1]):
            if NOT_RESTORED.match(f):
                continue
            shutil.copy2(os.path.join(baks[-1], f), os.path.join(GAME, f)); print('restored', f)
        return
    bak = os.path.join(GAME, '_backup_' + datetime.datetime.now().strftime('%Y%m%d_%H%M%S'))
    os.makedirs(bak)
    for src, dst in FILES:
        s, d = os.path.join(BUILD, src), os.path.join(GAME, dst)
        if not os.path.exists(s):
            sys.exit(f'missing {s}: run build.py first')
        if os.path.exists(d):
            shutil.copy2(d, os.path.join(bak, dst))
        shutil.copy2(s, d)
        print(f'installed {dst}')
    print(f'backups of replaced files: {bak}')
    if os.path.exists(os.path.join(GAME, 'LVNS3_DEBUG.EXE')):
        import subprocess
        dbg = os.path.join(BUILD, 'LVNS3DBG.PAK')
        if os.path.exists(dbg):
            shutil.copy2(dbg, os.path.join(GAME, 'LVNS3DBG.PAK')); print('installed LVNS3DBG.PAK (debug)')
        subprocess.run([sys.executable, os.path.join(os.path.dirname(os.path.abspath(__file__)), 'debugjump.py')],
                       check=True)


if __name__ == '__main__':
    main()
