"""build.py - one-command build of the English To Heart (VWF half-width EXE).

  python build.py                                   # the patch's own letters (tools/font/glyphs.png)
  python build.py --font FONT.ttf [--size 18] [--spacing 1]        # Latin letters from a TTF/OTF
  python build.py --knj myfont.KNJ --widths myfont_widths.bin     # a font you built/edited yourself

Steps (all output in build/, the game is not touched; use install.py for that):
  1. jptl.py build      script/*.txt -> build/script/script.txt
     merge_scripts.py   -> build/script/ScriptMerged.txt (+ report)
  2. knjfont.py         font -> build/font.KNJ + build/font_widths.bin
  3. scriptwrap.py      pixel word-wrap with the font's widths -> build/ScriptAutolinebroken.txt
  4. TH_Repack ConvertFile on a pristine copy of the ORIGINAL LVNS3SCN.PAK
  5. fix TABLE row 0 (0000.SCN) back to the original, verify every scene decodes and that every
     compiled scenario half is byte-identical to the original game logic
  6. vwfpatch.py        originals/LVNS3_half.exe -> build/LVNS3.exe with the width table
     exemenu.py         English menus/messages (exe_text_en.txt), menu bar and dialogs
  7. font is written into a copy of LVNS3DAT.PAK -> build/LVNS3DAT.PAK (font slot 0)
"""
import argparse, os, shutil, struct, subprocess, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from leafpak import read_pak, extract, split_scene, dec, KEY
import scncheck as sc

import paths
ROOT, GAME, REPACK = paths.ROOT, paths.GAME, paths.WORK
ORIG_SCN, ORIG_DAT, HALF_EXE = paths.ORIG_SCN, paths.ORIG_DAT, paths.HALF_EXE
ORIG_DATA_END = 0x11912A


def run(args, **kw):
    print('>', ' '.join(os.path.basename(a) if os.path.isabs(a) else a for a in args))
    r = subprocess.run(args, capture_output=True, text=True, encoding='utf-8', errors='replace', **kw)
    if r.returncode:
        print(r.stdout[-3000:], r.stderr[-3000:]); sys.exit(f'step failed: {args[1] if len(args) > 1 else args[0]}')
    return r.stdout


def compile_scn(a, merged, widths, scn_out, work, copy_to):
    py = sys.executable
    os.makedirs(work, exist_ok=True)
    wrapped = os.path.join(work, 'ScriptAutolinebroken.txt')
    print(run([py, os.path.join(HERE, 'scriptwrap.py'), merged, widths, wrapped, '--maxw', str(a.maxw), '--para-gap', str(a.para_gap),
               '--line-height', str(a.line_height)]))
    if copy_to:
        shutil.copy2(wrapped, os.path.join(copy_to, 'ScriptAutolinebroken.txt'))
    raw = open(wrapped, 'rb').read()
    open(wrapped, 'wb').write(raw.replace(b'\r\n', b'\n'))
    import threpack_names
    names_exe = threpack_names.OUT_EXE
    deps = [os.path.join(HERE, 'threpack_names.py'), paths.REPACK_C, paths.FONTTABLE_H]
    if not os.path.exists(names_exe) or any(os.path.getmtime(f) > os.path.getmtime(names_exe) for f in deps):
        run([py, os.path.join(HERE, 'threpack_names.py')])
    shutil.copy2(names_exe, os.path.join(work, 'th_repack'))
    shutil.copy2(paths.REPACK_TABLE, os.path.join(work, 'TABLE.TABLE'))
    shutil.copy2(ORIG_SCN, os.path.join(work, 'LVNS3SCN.PAK'))
    log = run([os.path.join(work, 'th_repack'), 'ConvertFile', 'ScriptAutolinebroken.txt'], cwd=work)
    errs = [l for l in log.splitlines() if 'ERROR' in l]
    if errs:
        sys.exit('TH_Repack: ' + '\n'.join(errs[:10]))
    pak = bytearray(open(os.path.join(work, 'LVNS3SCN.PAK'), 'rb').read())
    od, of = read_pak(ORIG_SCN)
    n = struct.unpack_from('<H', pak, 8)[0]; t0 = len(pak) - 24 * n
    tbl = bytearray(dec(pak[t0:]))
    names = [bytes(tbl[i * 24:i * 24 + 4]).decode() for i in range(n)]
    script = open(os.path.join(work, 'ScriptAutolinebroken.txt'), encoding='utf-8', errors='replace').read()
    in_script = {l.split()[1].upper() for l in script.splitlines() if l.startswith('ScenarioStart ')}
    for i in range(n):
        pos = struct.unpack_from('<I', tbl, i * 24 + 12)[0]
        if names[i].upper() not in in_script or (pos < ORIG_DATA_END and pos != of[i][1]):
            struct.pack_into('<III', tbl, i * 24 + 12, *of[i][1:4])
    struct.pack_into('<III', tbl, 12, *of[0][1:4])
    pak[t0:] = bytes((b + KEY[i % 11]) & 0xff for i, b in enumerate(tbl))
    open(scn_out, 'wb').write(pak)
    d2, f2 = read_pak(scn_out)
    injected = 0
    for i, f in enumerate(f2):
        s, t = split_scene(extract(d2, f))
        if f[1] >= ORIG_DATA_END:
            injected += 1
            so, _ = split_scene(extract(od, of[i]))
            n1 = struct.unpack_from('<H', s, 0)[0]; n2 = struct.unpack_from('<H', so, 0)[0]
            if n1 != n2 or bytes(s[2 + 2 * n1:]).rstrip(b'\0') != bytes(so[2 + 2 * n2 + 2:]).rstrip(b'\0'):
                sys.exit(f'{f[0]}: compiled scenario half differs from original - aborting')
        elif f[1:3] != of[i][1:3]:
            sys.exit(f'{f[0]}: points at unexpected data')
    print(f'{os.path.basename(scn_out)}: {len(f2)} scenes decode, {injected} English scenes injected, '
          f'all scenario halves identical to the original game logic')


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--font', help='TTF/OTF for the Latin glyphs')
    ap.add_argument('--font-index', type=int, default=0, help='font number inside a .ttc (1 = the proportional "P" face of a Japanese font)')
    ap.add_argument('--size', type=int, default=22); ap.add_argument('--spacing', type=float, default=1)
    ap.add_argument('--para-gap', type=int, default=12, help='extra pixels between paragraphs (0 = none)')
    ap.add_argument('--line-height', type=int, default=23, help='row step of the text in px (game: 23)')
    ap.add_argument('--shadow', choices=('game', '1', '2', 'outline'), default='2',
                    help='text shadow: game = original 1 px at (+2,+2); 1 or 2 = drop shadow block size; outline')
    ap.add_argument('--cell', type=int, choices=(16, 24), default=24,
                    help='glyph cell width: 24 = full-size cells (default), 16 = the half-width EXE as shipped')
    ap.add_argument('--knj', help='use this half-width KNJ instead of rendering --font')
    ap.add_argument('--widths', help='width table for --knj')
    ap.add_argument('--maxw', type=int, default=570)
    ap.add_argument('--menu-table', default=paths.EXE_TEXT, help='English EXE menu text')
    ap.add_argument('--no-menus', action='store_true', help='keep the EXE menus in Japanese')
    ap.add_argument('--fixed-names', action='store_true',
                    help='print Fujita/Hiroyuki/Hiro as fixed text instead of the player\'s names')
    ap.add_argument('--out', default=paths.BUILD)
    ap.add_argument('--debug', action='store_true',
                    help='also build LVNS3DBG.PAK (choices show their target scene) for LVNS3_DEBUG.EXE; '
                         'automatic when LVNS3_DEBUG.EXE is in the game folder')
    a = ap.parse_args()
    for f in (ORIG_SCN, ORIG_DAT, HALF_EXE):
        if not os.path.exists(f):
            sys.exit(f'{f} is missing: run tools/text.sh first')
    out = a.out; os.makedirs(out, exist_ok=True); os.makedirs(REPACK, exist_ok=True)
    py = sys.executable
    merged = os.path.join(REPACK, 'ScriptMerged.txt')
    print(run([py, os.path.join(HERE, 'jptl.py'), 'build', '--dir', paths.SCRIPT,
               '--out', os.path.join(REPACK, 'script.txt')]))

    print(run([py, os.path.join(HERE, 'merge_scripts.py'), '-o', merged]
              + (['--fixed-names'] if a.fixed_names else [])).split('notes:')[0])
    knj, widths = os.path.join(out, 'font.KNJ'), os.path.join(out, 'font_widths.bin')
    if a.knj:
        shutil.copy2(a.knj, knj); shutil.copy2(a.widths, widths)
    elif not a.font:
        print(run([py, os.path.join(HERE, 'knjfont.py'), 'overlay', os.path.join(paths.FONT_DIR, 'glyphs.png'),
                   '--base', ORIG_DAT, '-o', knj, '--widths-in', os.path.join(paths.FONT_DIR, 'font_widths.bin'),
                   '--widths', widths]))
    else:
        print(run([py, os.path.join(HERE, 'knjfont.py'), 'half', a.font, '--base', ORIG_DAT, '-o', knj,
                   '--widths', widths, '--size', str(a.size), '--spacing', str(a.spacing), '--cell', str(a.cell),
                   '--index', str(a.font_index)]))
    compile_scn(a, merged, widths, os.path.join(out, 'LVNS3SCN.PAK'), os.path.join(out, 'work'), out)
    if a.debug or os.path.exists(os.path.join(GAME, 'LVNS3_DEBUG.EXE')):
        import debugjump
        dbg = os.path.join(REPACK, 'ScriptMerged_debug.txt')
        print(f'debug script: {debugjump.annotate_choices(merged, dbg, ORIG_SCN)} choices labelled')
        compile_scn(a, dbg, widths, os.path.join(out, debugjump.DEBUG_PAK), os.path.join(out, 'work_debug'), None)
    exe_out = os.path.join(out, 'LVNS3.exe')
    print(run([py, os.path.join(HERE, 'vwfpatch.py'), 'patch', HALF_EXE, exe_out, '--widths', widths,
               '--cell', str(a.cell)]).splitlines()[0])
    if not a.no_menus:
        print(run([py, os.path.join(HERE, 'exemenu.py'), 'patch', exe_out, exe_out, '--table', a.menu_table,
                   '--shadow', a.shadow, '--para-gap', str(a.para_gap), '--line-height', str(a.line_height)]))
    exe_cd = os.path.join(out, 'LVNS3_CD.exe')
    shutil.copy2(exe_out, exe_cd)
    print(run([py, os.path.join(HERE, 'nocd.py'), exe_cd, '--keep-cd']).strip())
    print(run([py, os.path.join(HERE, 'nocd.py'), exe_out]).strip())
    dat_out = os.path.join(out, 'LVNS3DAT.PAK')
    shutil.copy2(ORIG_DAT, dat_out)
    run([py, os.path.join(HERE, 'knjfont.py'), 'install', knj, '--pak', dat_out])
    try:
        os.remove(dat_out + '.fontbak')
    except OSError:
        pass
    print(f'\nbuild complete in {out}:')
    for f in ('LVNS3.exe', 'LVNS3_CD.exe', 'LVNS3SCN.PAK', 'LVNS3DAT.PAK', 'font.KNJ', 'font_widths.bin', 'ScriptAutolinebroken.txt'):
        print(f'  {f:26} {os.path.getsize(os.path.join(out, f)):>10,} bytes')
    print('merge report: ' + merged + '.report.txt')


if __name__ == '__main__':
    main()
