"""jptl.py - translate untranslated scenes paragraph by paragraph.

  python jptl.py dump [DIR]                every scene -> DIR/SID.txt (default script/), to translate
  python jptl.py todo [DIR]                paragraphs still without English, per scene
  python jptl.py extract SID [SID...]      show the Japanese paragraphs of scenes, numbered
  python jptl.py build [--dir DIR] [--out F]   script/*.txt -> build/script/script.txt

A paragraph ("unit") is one text line of the original, including the player-name opcodes inside
it, shown as {姓} {名} {あだ名} {よみ} {カナ}. A translation file script/SID.txt has one line
per unit (dump writes them with the Japanese above each one as a # comment):   N<TAB>English text   (names written Hiroyuki / Fujita / Hiro, HIROYUKI / HIRO when
shouted). The unit's closing control code (@ = wait for click, \\ = end of page) is copied from
the original, so the English only needs its own mid-line @ / | codes. build rebuilds the text
half of each scene from the original with the English units in place; merge_scripts.py reads the
result like any other translation file. A paragraph written as just "+" is merged into the one
before it: its line is dropped (a page end \\ it had moves to the line before).
"""
import os, re, sys, glob, io
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from leafpak import read_pak, extract as pak_extract, split_scene
import scncheck as sc
import scndump as sd

ROOT = sc.ROOT
TL_DIR = sc.paths.SCRIPT
OUT = os.path.join(sc.paths.WORK, 'script.txt')
FIELD = {0xD1: '{姓}', 0xD8: '{名}', 0xDF: '{あだ名}', 0xE6: '{よみ}', 0xED: '{カナ}'}
ENDCODE = re.compile(r'[@\\|]*$')
MERGED = '+'
CODE_RANK = {'': 0, '|': 1, '@': 2, '\\': 3}
FAKE_UNIT = re.compile(r'^(?:\{\?[0-9A-F]{2}\})+$')


def load():
    d, files = read_pak(sc.DEFAULT_PAK)
    return d, files, {f[0][:4].upper(): i for i, f in enumerate(files)}


def text_half(d, files, index, sid):
    s, t = split_scene(pak_extract(d, files[index[sid]]))
    return sd.dump_block(t, False)


def units(lines):
    out, i, n = [], 0, len(lines)
    def field(j):
        m = re.match(r'SayName([0-9A-F]{2})$', lines[j].strip())
        return int(m.group(1), 16) if m else None
    while i < n:
        ln = lines[i]
        if not (ln.startswith('`') or field(i) is not None):
            i += 1; continue
        start, parts = i, []
        while i < n:
            ln = lines[i]
            if ln.startswith('`'):
                parts.append(ln[1:].lstrip(' ') if not parts else ln[1:].lstrip(' '))
                i += 1
                if i + 1 < n and lines[i].strip() == 'CancelNewLine' and field(i + 1) is not None:
                    i += 1; continue
                break
            f = field(i)
            if f is not None:
                run = f
                while i < n and field(i) is not None:
                    i += 1
                parts.append(FIELD.get(run, '{?%02X}' % run))
                if i < n and lines[i].startswith('`'):
                    continue
                break
            break
        text = ''.join(parts)
        code = ENDCODE.search(text).group(0)
        out.append((start, i, text[:len(text) - len(code)], code))
    return out


def scene_lines(d, files, index, sid):
    lines = text_half(d, files, index, sid)
    us = units(lines)
    ustart = {u[0]: (k, u) for k, u in enumerate(us, 1)}
    out, i = [], 0
    while i < len(lines):
        if i in ustart:
            k, u = ustart[i]
            out += [f'# {u[2]}{u[3]}', f'{k}\t']
            i = u[1]; continue
        ln = lines[i].strip()
        if ln.startswith(('ChangeCharacter', 'ClearAndLoadCharacter', 'LoadCharacterAndBg', 'Select', 'Choice', 'Jump')):
            out.append(f'#   [{ln}]')
        i += 1
    return out, len(us)


def cmd_dump(a):
    d, files, index = load()
    os.makedirs(a.dir, exist_ok=True)
    n = kept = 0
    for sid, i in sorted(index.items(), key=lambda x: x[1]):
        out, nu = scene_lines(d, files, index, sid)
        p = os.path.join(a.dir, sid + '.txt')
        if not nu:
            continue
        if os.path.exists(p):
            kept += 1; continue
        open(p, 'w', encoding='utf-8').write('\n'.join(out) + '\n')
        n += 1
    print(f'{n} scenes written to {a.dir}' + (f', {kept} already there (kept)' if kept else ''))


def cmd_todo(a):
    rows = []
    for p in sorted(glob.glob(os.path.join(a.dir, '*.txt'))):
        total = left = 0
        for ln in open(p, encoding='utf-8'):
            m = re.match(r'(\d+)(?:\t|$)(.*)$', ln.rstrip('\r\n'))
            if m:
                total += 1
                left += not m.group(2).strip()
        if left:
            rows.append((os.path.basename(p)[:4], left, total))
    lines = [f'{len(rows)} scenes not fully translated, {sum(r[1] for r in rows)} paragraphs left'
             ' (script/<scene>.txt)', '']
    lines += [f'{sid}  {left}/{total}' for sid, left, total in rows]
    out = '\n'.join(lines) + '\n'
    if a.out:
        open(a.out, 'w', encoding='utf-8').write(out)
        print(lines[0] + f' -> {a.out}')
    else:
        print(out, end='')


def cmd_extract(a):
    d, files, index = load()
    for sid in a.sids:
        lines = text_half(d, files, index, sid.upper())
        us = units(lines)
        ustart = {u[0]: (k, u) for k, u in enumerate(us, 1)}
        print(f'##### {sid.upper()}  ({len(us)} paragraphs)')
        i = 0
        while i < len(lines):
            if i in ustart:
                k, u = ustart[i]
                print(f'{k}\t{u[2]}{u[3]}')
                i = u[1]; continue
            ln = lines[i].strip()
            if ln.startswith('*'):
                print(ln)
            elif ln.startswith(('ChangeCharacter', 'ClearAndLoadCharacter', 'LoadCharacterAndBg')):
                print('   [' + ln + ']')
            elif ln.startswith(('Select', 'Choice', 'Jump')):
                print('   [' + ln + ']')
            i += 1


def cmd_build(a):
    d, files, index = load()
    out, report, built, scene_files = [], [], [], []
    for p in sorted(glob.glob(os.path.join(a.dir, '*.txt'))):
        sid = os.path.basename(p)[:4].upper()
        if sid not in index:
            report.append(f'{sid}: not a scene'); continue
        scene_files.append(p)
        tl = {}
        for n, ln in enumerate(open(p, encoding='utf-8'), 1):
            ln = ln.rstrip('\r\n')
            if not ln.strip() or ln.startswith('#'):
                continue
            m = re.match(r'(\d+)(?:\t|(?=\D)|$)(.*)$', ln)
            if not m:
                sys.exit(f'{p}:{n}: expected N<TAB>text')
            if int(m.group(1)) in tl:
                sys.exit(f'{p}:{n}: paragraph {m.group(1)} appears twice')
            tl[int(m.group(1))] = m.group(2).strip()
        lines = text_half(d, files, index, sid)
        us = units(lines)
        missing = [k for k in range(1, len(us) + 1) if k not in tl]
        extra = [k for k in tl if k > len(us)]
        if missing or extra:
            report.append(f'{sid}: SKIPPED - missing paragraphs {missing[:10]} extra {extra[:10]}'); continue
        if not any(t and t != MERGED for t in tl.values()):
            continue
        new, i, k = [], 0, 0
        starts = {u[0]: u for u in us}
        last = None
        bad = None
        while i < len(lines):
            if i in starts:
                u = starts[i]; k += 1
                if FAKE_UNIT.match(u[2]):
                    new += lines[u[0]:u[1]]
                    i = u[1]; continue
                if tl[k] == MERGED:
                    if last is None:
                        bad = k; break
                    prev_code = ENDCODE.search(new[last]).group(0)
                    if CODE_RANK.get(u[3], 0) > CODE_RANK.get(prev_code, 0):
                        new[last] = new[last][:len(new[last]) - len(prev_code)] + u[3]
                    i = u[1]; continue
                if not tl[k]:
                    new += lines[u[0]:u[1]]
                    last = len(new) - 1
                    i = u[1]; continue
                en = ENDCODE.sub('', tl[k])
                new.append('` ' + en + u[3])
                last = len(new) - 1
                i = u[1]; continue
            if lines[i].startswith('*'):
                last = None
            new.append(lines[i]); i += 1
        if bad:
            report.append(f'{sid}: SKIPPED - paragraph {bad} is "+" but has no paragraph before it in its block'); continue
        out += [f'ScenarioStart {sid} {index[sid]:04d}']
        out += new + ['TextEnd', '']
        report.append(f'{sid}: {len(us)} paragraphs')
        built.append(p)
    clean = []
    for n, line in enumerate(out):
        if line is None:
            continue
        if line == 'UnknownOpcode_25':
            if clean and clean[-1] == 'CancelNewLine':
                clean.pop()
            continue
        m = re.match(r'UnknownOpcode_([0-9A-F]{2})$', line)
        if m and clean and clean[-1].startswith('Wait ') and n + 1 < len(out) \
                and re.match(r'SayName[0-9A-F]{2}$', out[n + 1]):
            clean[-1] += f' {m.group(1).lower()} {out[n + 1][7:].lower()}'
            out[n + 1] = None
            continue
        clean.append(line)
    out = clean
    open(a.out, 'w', encoding='utf-8', newline='').write('\r\n'.join(out) + '\r\n')
    print(f'wrote {a.out}: {sum(1 for r in report if "paragraphs" in r and "SKIPPED" not in r)} scenes')
    for r in report:
        if 'SKIPPED' in r or 'not a scene' in r:
            print('  ' + r)


def main():
    import argparse
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    s = p.add_subparsers(dest='cmd', required=True)
    du = s.add_parser('dump'); du.add_argument('dir', nargs='?', default=TL_DIR); du.set_defaults(f=cmd_dump)
    t = s.add_parser('todo'); t.add_argument('dir', nargs='?', default=TL_DIR); t.add_argument('--out')
    t.set_defaults(f=cmd_todo)
    e = s.add_parser('extract'); e.add_argument('sids', nargs='+'); e.set_defaults(f=cmd_extract)
    b = s.add_parser('build')
    b.add_argument('--dir', default=TL_DIR, help='folder of N<TAB>text translation files')
    b.add_argument('--out', default=OUT, help='output merged script')
    b.set_defaults(f=cmd_build)
    a = p.parse_args(); a.f(a)


if __name__ == '__main__':
    main()
