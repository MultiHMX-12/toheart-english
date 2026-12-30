"""package.py - build the single-file installer ToHeart_EN_Patch.exe (NSIS) from a finished build.

  TH_INMM=folder python package.py [--out DIR]     # default out/

Stages installer/files/ for installer/ToHeart_EN.nsi:
  files/LVNS3.EXE                   build/LVNS3_CD.exe  (English, needs the CD, CD audio)
  files/LVNS3_NOCD.EXE              build/LVNS3.exe     (English, no disc check, BGM via _inmm.dll)
  files/LVNS3DAT.PAK, LVNS3SCN.PAK  build/
  files/inmm/                       _inmm.dll, _inmmserv.exe, _inmmcnf.exe, _inmmcnf.ini from TH_INMM
  files/launch.sh                   installer/launch.sh (Linux: starts _inmmserv.exe, then the game)
  files/_inmm_sound.reg             installer/_inmm_sound.reg (_inmm.dll: common audio types via DirectShow)
rebuilds installer/ostcopy.exe (MinGW) and runs makensis. Also writes ToHeart_EN_Patch.zip with the
same files for applying by hand: LVNS3.EXE (CD version), the two PAKs and readme.txt at the top,
and noCD/ with the No-CD LVNS3.EXE, the _inmm files and launch.sh.
"""
import argparse, os, shutil, subprocess, sys
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
INST = os.path.join(ROOT, 'installer')
BUILD = os.path.join(ROOT, 'build')
INMM_DIR = os.environ.get('TH_INMM', '')
FILES = [('LVNS3_CD.exe', 'LVNS3.EXE'), ('LVNS3.exe', 'LVNS3_NOCD.EXE'),
         ('LVNS3DAT.PAK', 'LVNS3DAT.PAK'), ('LVNS3SCN.PAK', 'LVNS3SCN.PAK')]
INMM = ['_inmm.dll', '_inmmserv.exe', '_inmmcnf.exe', '_inmmcnf.ini']


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--out', default=os.path.join(ROOT, 'out'))
    a = ap.parse_args()
    makensis, gcc = shutil.which('makensis'), shutil.which('i686-w64-mingw32-gcc')
    missing = [os.path.join(BUILD, s) for s, _ in FILES if not os.path.exists(os.path.join(BUILD, s))]
    if not INMM_DIR:
        sys.exit('set TH_INMM to the folder with _inmm.dll, _inmmserv.exe, _inmmcnf.exe, _inmmcnf.ini')
    missing += [os.path.join(INMM_DIR, f) for f in INMM if not os.path.exists(os.path.join(INMM_DIR, f))]
    if missing:
        sys.exit('missing (run build.py first): ' + ', '.join(missing))
    if not makensis:
        sys.exit('makensis not found (NSIS: paru -S nsis)')
    if gcc:
        subprocess.run([gcc, '-O2', '-Wall', '-municode', '-mwindows', '-static', 'ostcopy.c', '-o', 'ostcopy.exe'],
                       cwd=INST, check=True)
    files = os.path.join(INST, 'files')
    if os.path.exists(files):
        shutil.rmtree(files)
    os.makedirs(os.path.join(files, 'inmm'))
    for s, d in FILES:
        shutil.copy2(os.path.join(BUILD, s), os.path.join(files, d))
    for f in INMM:
        shutil.copy2(os.path.join(INMM_DIR, f), os.path.join(files, 'inmm', f))
    shutil.copy2(os.path.join(INST, 'launch.sh'), os.path.join(files, 'launch.sh'))
    shutil.copy2(os.path.join(INST, '_inmm_sound.reg'), os.path.join(files, '_inmm_sound.reg'))
    subprocess.run([makensis, '-V2', 'ToHeart_EN.nsi'], cwd=INST, check=True)
    os.makedirs(a.out, exist_ok=True)
    out = os.path.join(a.out, 'ToHeart_EN_Patch.exe')
    shutil.move(os.path.join(INST, 'ToHeart_EN_Patch.exe'), out)
    zout = os.path.join(a.out, 'ToHeart_EN_Patch.zip')
    make_zip(files, zout)
    shutil.rmtree(files)
    print(f'{out}: {os.path.getsize(out):,} bytes')
    print(f'{zout}: {os.path.getsize(zout):,} bytes')


def make_zip(files, zout):
    import zipfile
    entries = [('LVNS3.EXE', 'LVNS3.EXE'), ('LVNS3DAT.PAK', 'LVNS3DAT.PAK'), ('LVNS3SCN.PAK', 'LVNS3SCN.PAK'),
               ('LVNS3_NOCD.EXE', 'noCD/LVNS3.EXE'), ('launch.sh', 'noCD/launch.sh'),
               ('_inmm_sound.reg', 'noCD/_inmm_sound.reg')]
    entries += [(os.path.join('inmm', f), 'noCD/' + f) for f in INMM]
    if os.path.exists(zout):
        os.remove(zout)
    with zipfile.ZipFile(zout, 'w', zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        z.write(os.path.join(INST, 'readme.txt'), 'readme.txt')
        for src, name in entries:
            z.write(os.path.join(files, src), name)


if __name__ == '__main__':
    main()
