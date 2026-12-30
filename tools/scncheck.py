"""scncheck.py - structural validator for TH_Repack scripts against the ORIGINAL game scenes.

For every `ScenarioStart` block it compiles the opcode lines (ignoring the text itself) and
compares them with the opcodes decompiled from the original LVNS3SCN.PAK:
  * scenario (DATA) part: must match exactly (it is game logic: jumps, flags, choices)
  * text part: same opcode sequence, ignoring the ones the text itself produces
    (NewLine B0, WaitKey B2, WaitPage B3, Wait B7 from '|') and same label count
  * ScenarioStart index == table index in the PAK
  * warning (not a problem): pauses (Wait) the original puts between pieces of text but the
    script bunches after one line

  python scncheck.py SCRIPT.txt [--pak LVNS3SCN.PAK] [-v]
"""
import argparse, os, re, struct, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from leafpak import read_pak, extract, split_scene

HERE = os.path.dirname(os.path.abspath(__file__))
import paths
ROOT = paths.ROOT
DEFAULT_PAK = paths.ORIG_SCN

ARGLEN = {}
for m in re.finditer(r'\{0x([0-9a-fA-F]{2}), std::make_tuple\("(\w+)", (-?\d+)\)\}',
                     open(paths.OPCODES_H).read()):
    ARGLEN[int(m.group(1), 16)] = int(m.group(3))

_src = open(paths.REPACK_C, encoding='utf-8', errors='replace').read()
_conv = _src[_src.index('int ConvertFile()'):]
_names = re.findall(r'"(\w+)"', _conv[_conv.index('ropcodes2'):_conv.index('int ropcodes1')])
_bytes = [int(x, 16) for x in re.findall(r'0x([0-9a-fA-F]{2})', _conv[_conv.index('int ropcodes1'):_conv.index('FILE *InputText')])]
MNEMONIC = dict(zip(_names, _bytes))
MNEMONIC.update({'WaitClick': 0x25, 'FillScreen': 0x3F})
ARGLEN.update({0x25: 0, 0x3F: 1})
ARGLEN[0xBE] = 3
ALIASES = {'AkariPoints': '14', 'WhiteBG': 'fe'}
SAYNAME = {b for b in ARGLEN if 0xD1 <= b <= 0xF2}
TEXT_IMPLIED = {0xB0, 0xB2, 0xB3, 0xB7, 0xAF} | SAYNAME


def title_len(block, p, is_data):
    L = 1 + {1: 3, 2: 3, 8: 4}.get(block[p], 0)
    while is_data and p + L < len(block) and block[p + L] < 0x20:
        L += 1
    return L


def decompile(block, is_data):
    n = struct.unpack_from('<H', block, 0)[0]
    p = 2 + 2 * n + (2 if is_data else 0)
    ops = []
    while p < len(block):
        b = block[p]
        if b < 0x20:
            p += 2; continue
        p += 1
        L = ARGLEN.get(b)
        if L is None:
            ops.append((b, b'?')); continue
        if b == 0x21:
            L = title_len(block, p, is_data)
        elif b == 0x24:
            L = 2 + 2 * block[p + 1]
        elif b == 0x2B:
            q = p
            while not (block[q - 1] == 0x20 and block[q] == 0x20) or q == p:
                q += 1
            L = q - p - 1
        ops.append((b, bytes(block[p:p + L]))); p += L
    return n, ops


def parse_script(path):
    s = open(path, 'rb').read().decode('utf-8', 'replace').replace('\r\n', '\n')
    parts = re.split(r'^ScenarioStart (\S+)[ \t]*(\S*)\n', s, flags=re.M)
    return [(parts[i].upper(), parts[i + 1], parts[i + 2]) for i in range(1, len(parts), 3)]


def assemble_ops(lines):
    labels, ops, errs = 0, [], []
    for ln in lines:
        if not ln.strip() or ln.startswith(';;') or ln.startswith('`') or ln.startswith('CancelNewLine'):
            continue
        if ln.startswith('*'):
            labels += 1; continue
        toks = ln.split()
        cur = None
        for t in toks:
            if cur is None:
                if t not in MNEMONIC:
                    errs.append(f'unknown opcode {t!r}'); break
                cur = [MNEMONIC[t], bytearray()]
            elif t == '>':
                ops.append((cur[0], bytes(cur[1]))); cur = None
            else:
                t = ALIASES.get(t, t)
                try:
                    cur[1].append(int(t, 16) & 0xff)
                except ValueError:
                    errs.append(f'bad argument {t!r} in {ln.strip()!r}')
        if cur is not None:
            ops.append((cur[0], bytes(cur[1])))
    return labels, ops, errs


def is_name(b):
    return 0xD1 <= b <= 0xEF and b != 0xD7


def pause_tokens_original(text_half):
    n = struct.unpack_from('<H', text_half, 0)[0]
    blocks, cur, p = [], [], 2 + 2 * n
    while p < len(text_half):
        b = text_half[p]
        if b < 0x20:
            if cur[-1:] != ['T']:
                cur.append('T')
            p += 2; continue
        p += 1
        if b == 0xAF:
            blocks.append(cur); cur = []
        elif b == 0xB7:
            cur.append('W')
        elif b in (0xB0, 0xB2, 0xB3):
            cur.append('B')
        elif is_name(b) and cur[-1:] != ['T']:
            cur.append('T')
        p += max(ARGLEN.get(b) or 0, 0)
    return blocks


def pause_tokens_script(text):
    blocks, cur = [], None
    for ln in text.split('\n'):
        if ln.startswith('*'):
            if cur is not None:
                blocks.append(cur)
            cur = []
            continue
        if cur is None:
            continue
        if ln.startswith('` ') or (ln.startswith('SayName') and is_name(MNEMONIC.get(ln.split()[0], 0))):
            if cur[-1:] != ['T']:
                cur.append('T')
            if ln.rstrip().endswith(('@', '\\')):
                cur.append('B')
        elif ln.startswith('Wait '):
            cur.append('W')
    if cur is not None:
        blocks.append(cur)
    return blocks


def pauses_into_text(tokens):
    tokens = [t for t in tokens if t != 'B']
    return sum(1 for a, b in zip(tokens, tokens[1:]) if a == 'W' and b == 'T')


def pause_check(text, original_text_half):
    out = []
    for k, (s, o) in enumerate(zip(pause_tokens_script(text), pause_tokens_original(original_text_half))):
        ns, no = pauses_into_text(s), pauses_into_text(o)
        if ns < no:
            out.append(f'*{k:02x}: {ns} pause(s) between text, original {no}')
    return out


def check(script, pak, verbose=False):
    d, files = read_pak(pak)
    index = {f[0][:4].upper(): i for i, f in enumerate(files)}
    problems, warnings = {}, {}
    seen = {}
    for sid, num, body in parse_script(script):
        p = []
        if sid in seen:
            p.append('duplicate scene (also earlier in file)')
        seen[sid] = 1
        if sid not in index:
            problems[sid] = ['not in PAK']; continue
        if not num or int(num, 10) != index[sid]:
            p.append(f'ScenarioStart index {num!r} should be {index[sid]:04d}')
        own_text = body.split('ScenarioEnd', 1)[1] if 'ScenarioEnd' in body else body
        pw = pause_check(own_text.split('TextEnd', 1)[0], split_scene(extract(d, files[index[sid]]))[1])
        if pw:
            warnings[sid] = pw
        if 'TextEnd' not in body:
            p.append('missing TextEnd'); problems[sid] = p; continue
        scen, text = body.split('ScenarioEnd', 1) if 'ScenarioEnd' in body else (None, body)
        text = text.split('TextEnd', 1)[0]
        os_, ot = split_scene(extract(d, files[index[sid]]))
        on, oops = decompile(os_, True)
        tn, tops = decompile(ot, False)
        sn, sops, e1 = assemble_ops(scen.split('\n')) if scen is not None else (on, oops, [])
        xn, xops, e2 = assemble_ops(text.split('\n'))
        p += e1 + e2
        if sn != on:
            p.append(f'scenario labels {sn} vs original {on}')
        flat = lambda ops: b''.join(bytes([o]) + a for o, a in ops)
        if flat(sops) != flat(oops):
            A = [f'{o:02X} {a.hex(" ")}'.strip() for o, a in oops]
            B = [f'{o:02X} {a.hex(" ")}'.strip() for o, a in sops]
            import difflib
            dl = [x for x in difflib.unified_diff(A, B, lineterm='', n=0) if x[:1] in '+-' and x[:3] not in ('+++', '---')]
            p.append('scenario differs: ' + ', '.join(x.replace('-', 'orig ', 1) if x[0] == '-' else x.replace('+', 'script ', 1) for x in dl[:6]))
        if xn != tn:
            p.append(f'text labels {xn} vs original {tn}')
        f1 = [o for o in xops if o[0] not in TEXT_IMPLIED]
        f2 = [o for o in tops if o[0] not in TEXT_IMPLIED]
        if f1 != f2:
            k = next((i for i, (a, b) in enumerate(zip(f1, f2)) if a != b), min(len(f1), len(f2)))
            p.append(f'text opcodes differ at #{k}: script {f1[k] if k < len(f1) else None} vs original {f2[k] if k < len(f2) else None}')
        if p:
            problems[sid] = p
    check.warnings = warnings
    return seen, problems


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('script'); ap.add_argument('--pak', default=DEFAULT_PAK); ap.add_argument('-v', action='store_true')
    a = ap.parse_args()
    seen, problems = check(a.script, a.pak, a.v)
    print(f'{len(seen)} scenes checked, {len(problems)} with problems')
    for sid, p in problems.items():
        print(f'  {sid}: ' + ' | '.join(p))
    w = check.warnings
    if w:
        print(f'pauses: {len(w)} scenes put Waits after a line where the original has them between pieces '
              f'of text (... Wait ... Wait ...): split the line into pieces with CancelNewLine + Wait between')
        for sid, p in w.items():
            print(f'  {sid}: ' + ' | '.join(p))
    sys.exit(1 if problems else 0)


if __name__ == '__main__':
    main()
