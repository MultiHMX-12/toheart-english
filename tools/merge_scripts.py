"""merge_scripts.py - merge every English To Heart script file into one clean script.

  python merge_scripts.py [-o build/script/ScriptMerged.txt]

Output is an UNWRAPPED script (no '>' breaks): run scriptwrap.py on it with the width table of
the font you use, then TH_Repack ConvertFile (build.py does all of it).

What it does, per scene (first source in SOURCES wins):
  * scenario half (game logic, no text) is REGENERATED from the original game data, which
    removes leftover test jumps / dropped opcodes. Scenes where this changed something are listed.
  * text half is taken from the translation, with fixes:
      - '>' line breaks removed (re-wrapped later by pixel width)
      - old decompiler mnemonics renamed: ClearText->Nazo79, ClearScreen->Nazo44,
        SetTextOffset->SetTextHOffset
      - SayName runs (player-name characters) replaced by the English name; '&~' (= さん) -> 'san'
      - ellipses / smart quotes / Shift-JIS mojibake normalised to the supported charset
  * scenes whose text half is structurally incomplete (label count differs from the original)
    are skipped and reported, because a missing text block crashes the game.
A report is written next to the output (<out>.report.txt).
"""
import argparse, os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from leafpak import read_pak, extract, split_scene
import scncheck as sc
import scndump as sd
import honorifics

ROOT = sc.ROOT
SRC = sc.paths.WORK

SOURCES = ['script.txt']


RENAME = {'ClearText': 'Nazo79', 'ClearScreen': 'Nazo44', 'SetTextOffset': 'SetTextHOffset'}
NAMES = {0xD1: 'Fujita', 0xD8: 'Hiroyuki', 0xDF: 'Hiro', 0xED: 'Hiroyuki', 0xE6: 'H-'}
CHARFIX = [
    ('…‥', '.....'), ('‥…', '.....'), ('…', '...'), ('‥', '..'),
    ('�c', '...'), ('�d', '..'),
    ('“', '"'), ('”', '"'), ('‘', "'"), ('’', "'"),
    ('—', '--'), ('–', '-'), ('　', ' '), (' ', ' '),
    ('！', '!'), ('？', '?'),
]


def read_scenes(fn):
    raw = open(os.path.join(SRC, fn), 'rb').read().decode('utf-8', 'replace').lstrip('﻿')
    s = raw.replace('\r\n', '\n')
    parts = re.split(r'^ScenarioStart (\S+)[ \t]*(\S*)\n', s, flags=re.M)
    return [(parts[i].upper(), parts[i + 1], parts[i + 2]) for i in range(1, len(parts), 3)]


def split_halves(body):
    if 'ScenarioEnd' in body:
        scen, text = body.split('ScenarioEnd', 1)
    else:
        scen, text = None, body
    if 'TextEnd' not in text:
        return scen, None
    return scen, text.split('TextEnd', 1)[0].split('\n')


def fix_text_lines(lines, log):
    out = []
    i = 0
    while i < len(lines):
        ln = lines[i].rstrip('\r')
        tok = ln.split(' ', 1)[0]
        if tok in RENAME:
            ln = RENAME[tok] + ln[len(tok):]
        if tok.startswith('SayName'):
            run = []
            while i < len(lines) and lines[i].startswith('SayName'):
                run.append(int(lines[i].strip()[7:9], 16)); i += 1
            name = 'Hiroyuki' if run[0] == 0xE6 and len(run) > 1 else next((NAMES[b] for b in run if b in NAMES), 'Hiroyuki')
            if out and out[-1] == 'CancelNewLine':
                out.pop()
            if out and out[-1].startswith('` '):
                out[-1] = out[-1] + name
            else:
                out.append('` ' + name)
            if i < len(lines) and lines[i].startswith('` '):
                out[-1] = out[-1] + lines[i].rstrip('\r')[2:]
                i += 1
            log['sayname'] += 1
            continue
        if ln.startswith('`') and not ln.startswith('` '):
            ln = '` ' + ln[1:]
        out.append(ln)
        i += 1
    return [normalize(l) if l.startswith('` ') else l for l in out]


def normalize(ln):
    body = ln[2:].replace('>', ' ')
    for a, b in CHARFIX:
        body = body.replace(a, b)
    body = body.replace("I'm &~ {}.", 'Class 2-B, Hiroyuki Fujita.')
    body = body.replace('~&', 'Hiroyuki').replace('-&~', '-san').replace('&~', 'Hiroyuki-san')
    body = body.replace('{}', 'Fujita')
    body = re.sub(r'\*\[([^\]]*)\]\s*\*', lambda m: '*' + m.group(1).strip() + '*', body)
    body = body.replace('[', '').replace(']', '')
    body = re.sub(r'\s*\^', '', body)
    body = re.sub(r';\s*([a-z])', lambda m: '. ' + m.group(1).upper(), body).replace(';', ',')
    body = re.sub(r' {2,}', ' ', body)
    body = re.sub(r"\bYcDonalds\b", "YcDonald's", body).replace('Satou', 'Sato')
    body = re.sub(r'\bHAWA(?:WA)*W?\b', lambda m: m.group(0).capitalize(), body)
    body = re.sub(r'\bYuki(i*)\b', lambda m: 'Hiroyuki-cha' + 'a' * len(m.group(1)) + 'n', body)
    body = re.sub(r'\bYUKI(I*)\b', lambda m: 'HIROYUKI-CHA' + 'A' * len(m.group(1)) + 'N', body)
    if PLAYER_NAMES:
        body = name_placeholders(body)
    return '` ' + body


PLAYER_NAMES = True
NAME_PLACEHOLDERS = [(r'\bHIROYUKII*\b', '{ED}'),
                     (r'\bHIROO*\b', '{E6}'),
                     (r'\bH-Hiroyuki\b', '{ST}-{D8}'),
                     (r'\bHiroyuki\b', '{D8}'),
                     (r'\bFujita\b', '{D1}'),
                     (r'\bHiro\b', '{DF}')]


LINE_FIXES = os.path.join(ROOT, 'line_fixes.txt')


def load_fixes(path=LINE_FIXES):
    fixes = []
    if not os.path.exists(path):
        return fixes
    for n, ln in enumerate(open(path, encoding='utf-8'), 1):
        ln = ln.rstrip('\r\n')
        if not ln.strip() or ln.lstrip().startswith('#'):
            continue
        p = ln.split('\t')
        if len(p) != 3:
            sys.exit(f'{path}:{n}: expected SCENE<TAB>old<TAB>new')
        sid, old, new = p
        if PLAYER_NAMES:
            old, new = name_placeholders(old), name_placeholders(new)
        fixes.append([sid.upper(), old, new, n, 0])
    return fixes


def apply_fixes(sid, text, fixes):
    out = []
    for ln in text:
        if ln.startswith('` '):
            for f in fixes:
                if (f[0] == '*' or f[0] == sid) and f[1] in ln:
                    f[4] += ln.count(f[1])
                    ln = ln.replace(f[1], f[2])
        out.append(ln)
    return out


def name_placeholders(body):
    for pat, rep in NAME_PLACEHOLDERS:
        body = re.sub(pat, rep, body)
    return body


VISUAL = {0x3C, 0x42, 0x43, 0xBD, 0xBF, 0xC0, 0xC1, 0xC2, 0xC3, 0xC4, 0xC6}
NOARG = {b for b, L in sc.ARGLEN.items() if L == 0}


def repair_text_ops(sid, fn, text, orig_t, report):
    import difflib
    out = []
    for ln in text:
        tok = ln.split(' ', 1)[0]
        if tok == 'DisplayMessage':
            report.append(f'{sid} ({fn}): removed stray "{ln.strip()}" from text half'); continue
        if tok in sc.MNEMONIC and sc.MNEMONIC[tok] in NOARG and ln.strip() != tok and ' > ' not in ln and not ln.startswith('`'):
            report.append(f'{sid} ({fn}): "{ln.strip()}" takes no arguments -> "{tok}"'); ln = tok
        out.append(ln)
    ops, where = [], []
    for i, ln in enumerate(out):
        if not ln.strip() or ln[0] in '`*;' or ln.startswith('CancelNewLine'):
            continue
        n, o, _ = sc.assemble_ops([ln])
        for x in o:
            if x[0] not in sc.TEXT_IMPLIED:
                ops.append(x); where.append(i)
    orig = [x for x in sc.decompile(orig_t, False)[1] if x[0] not in sc.TEXT_IMPLIED]
    inserts = []
    sm = difflib.SequenceMatcher(a=orig, b=ops, autojunk=False)
    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        if tag == 'delete':
            lost = [x for x in orig[i1:i2] if x[0] in VISUAL]
            if lost:
                at = where[j1] if j1 < len(where) else len(out)
                inserts.append((at, lost))
    for at, lost in sorted(inserts, reverse=True):
        lines = [sd.op_line(b, a) for b, a in lost]
        out[at:at] = lines
        report.append(f'{sid} ({fn}): restored lost visual opcode(s): ' + ', '.join(lines))
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('-o', '--out', default=os.path.join(SRC, 'ScriptMerged.txt'))
    ap.add_argument('--pak', default=sc.DEFAULT_PAK)
    ap.add_argument('--fixed-names', action='store_true',
                    help='write Fujita/Hiroyuki/Hiro as fixed text instead of the player\'s names')
    a = ap.parse_args()
    global PLAYER_NAMES
    PLAYER_NAMES = not a.fixed_names
    d, files = read_pak(a.pak)
    index = {f[0][:4].upper(): i for i, f in enumerate(files)}
    chosen, report = {}, []
    log = {'sayname': 0}
    hlog = {'added': 0, 'by': {}}
    fixes = load_fixes()
    for fn in SOURCES:
        for sid, num, body in read_scenes(fn):
            if sid in chosen:
                continue
            if sid not in index:
                report.append(f'{sid} ({fn}): not a scene in the PAK, skipped'); continue
            scen, text = split_halves(body)
            if text is None:
                report.append(f'{sid} ({fn}): SKIPPED - no TextEnd, translation unfinished'); continue
            orig_s, orig_t = split_scene(extract(d, files[index[sid]]))
            new_scen = sd.dump_block(orig_s, True)
            if scen is not None:
                n1, o1, _ = sc.assemble_ops([RENAME.get(l.split(' ', 1)[0], l.split(' ', 1)[0]) + (' ' + l.split(' ', 1)[1] if ' ' in l else '') for l in scen.split('\n')])
                n2, o2, _ = sc.assemble_ops(new_scen)
                flat = lambda ops: b''.join(bytes([o]) + x for o, x in ops)
                if flat(o1) != flat(o2) or n1 != n2:
                    report.append(f'{sid} ({fn}): scenario half differed from the original -> restored original')
            elif fn != 'script.txt':
                report.append(f'{sid} ({fn}): had no scenario half -> generated from the original')
            text = fix_text_lines(text, log)
            text = honorifics.restore(text, sd.dump_block(orig_t, False), hlog, sid)
            text = apply_fixes(sid, text, fixes)
            text = repair_text_ops(sid, fn, text, orig_t, report)
            tn = sc.decompile(orig_t, False)[0]
            xn = sum(1 for l in text if l.startswith('*'))
            if xn != tn:
                report.append(f'{sid} ({fn}): SKIPPED - text has {xn} blocks, original has {tn} (incomplete translation)'); continue
            chosen[sid] = (fn, new_scen, text)
    out = []
    for sid in sorted(chosen, key=lambda s: index[s]):
        fn, scen, text = chosen[sid]
        out += [';;///////////////////////////////////////////////////', f'ScenarioStart {sid} {index[sid]:04d}']
        out += scen + ['ScenarioEnd']
        while text and not text[-1].strip():
            text.pop()
        out += text + ['TextEnd', '']
    open(a.out, 'w', encoding='utf-8', newline='').write('\r\n'.join(out) + '\r\n')
    cmap = set(sd.sc.MNEMONIC)
    from knjfont import CHARMAP, EXTENDED
    ok = set(CHARMAP) | set(EXTENDED) | set('@|\\')
    bad = {}
    for l in out:
        if l.startswith('` '):
            for c in re.sub(r'\{(D1|D8|DF|E6|ED|ST)\}', '', l[2:]):
                if c not in ok:
                    bad[c] = bad.get(c, 0) + 1
    blocks = {}
    for i, f in enumerate(files):
        b = f[0][:2]; blocks.setdefault(b, [0, 0]); blocks[b][0] += 1
        if f[0][:4].upper() in chosen:
            blocks[b][1] += 1
    rep = [f'merged {len(chosen)} scenes into {a.out}', f'SayName runs replaced by names: {log["sayname"]}',
           f'honorifics restored from the Japanese: {hlog["added"]}: ' + ', '.join(f'{k} {v}' for k, v in sorted(hlog['by'].items(), key=lambda x: -x[1])),
           f'Lemmy English words put in capitals: {hlog.get("caps", 0)}',
           f'line fixes (line_fixes.txt): {sum(1 for f in fixes if f[4])} applied, {sum(f[4] for f in fixes)} replacements'
           + ''.join(f'\n  NOT FOUND line {f[3]}: {f[0]} {f[1][:60]!r}' for f in fixes if not f[4]),
           'honorifics in the Japanese with no matching name in the English block (reworded lines): ' + ', '.join(f'{k} {v}' for k, v in sorted(hlog.get('missing', {}).items(), key=lambda x: -x[1])), '']
    rep += ['per block (scenes translated / total):'] + [f'  {b}xx {v[1]:4} / {v[0]:4}' for b, v in sorted(blocks.items())] + ['']
    rep += ['notes:'] + ['  ' + r for r in report] + ['']
    rep += ['unsupported characters left in text (fix by hand):'] + [f'  {c!r} x{n}' for c, n in sorted(bad.items(), key=lambda x: -x[1])]
    open(a.out + '.report.txt', 'w', encoding='utf-8').write('\n'.join(rep) + '\n')
    print('\n'.join(rep))


if __name__ == '__main__':
    main()
