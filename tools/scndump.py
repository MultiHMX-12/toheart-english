"""scndump.py - decompile ORIGINAL To Heart scenes into TH_Repack script syntax.

  python scndump.py 0815 [0816 ...]          -> prints the scenes (Japanese text in ` lines)
  python scndump.py 04xx -o shiho_jp.txt     -> every scene whose id starts with 04
  python scndump.py ALL -o all_jp.txt

Output is directly usable as a translation template: translate the ` lines, keep every other
line. Opcode mnemonics are TH_Repack's (main_modded.c), so a translated file compiles as-is.
Text conventions (same as TH_Repack): line end = NewLine, '@' = WaitKey, '\\' = WaitPage +
EndTextBlk, '|' = Wait 32. Opcodes in mid-sentence are emitted on their own line preceded by
CancelNewLine so the sentence continues on the same line.
"""
import argparse, os, re, struct, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from leafpak import read_pak, extract, split_scene
import scncheck as sc

ROOT = sc.ROOT
NAME = {v: k for k, v in sc.MNEMONIC.items()}
for b in sc.SAYNAME:
    NAME[b] = f'SayName{b:02X}'
FT = re.findall(r'"((?:[^"\\]|\\.)*)"',
                open(sc.paths.FONTTABLE_H, encoding='utf-8').read().split('{', 1)[1])


def ops_with_pos(block, is_data):
    n = struct.unpack_from('<H', block, 0)[0]
    offs = [struct.unpack_from('<H', block, 2 + 2 * i)[0] for i in range(n)]
    p = 2 + 2 * n + (2 if is_data else 0)
    out = []
    while p < len(block):
        b = block[p]; start = p
        if b < 0x20:
            out.append((start, 'ch', (b << 8) | block[p + 1])); p += 2; continue
        p += 1
        L = sc.ARGLEN.get(b, 0)
        if b == 0x21:
            L = sc.title_len(block, p, is_data)
        elif b == 0x24:
            L = 2 + 2 * block[p + 1]
        elif b == 0x2B:
            q = p
            while not (block[q] == 0x20 and block[q + 1] == 0x20):
                q += 1
            L = q - p + 1
        out.append((start, 'op', (b, bytes(block[p:p + L])))); p += L
    return offs, out


def op_line(b, args):
    return (NAME.get(b, f'UnknownOpcode_{b:02X}') + ''.join(f' {x:02x}' for x in args)).strip()


def dump_block(block, is_data):
    offs, items = ops_with_pos(block, is_data)
    labels = {}
    for i, o in enumerate(offs):
        labels.setdefault(o, []).append(i)
    lines, text = [], None

    def flush(cancel):
        nonlocal text
        if text is not None:
            lines.append('` ' + text)
            if cancel:
                lines.append('CancelNewLine')
            text = None

    k = 0
    while k < len(items):
        pos, kind, v = items[k]
        if pos in labels:
            flush(True)
            for l in labels[pos]:
                if lines:
                    lines.append('')
                lines.append(f'*{l:02x}')
        if kind == 'ch':
            text = (text or '') + (FT[v] if v < len(FT) else f'[{v:04X}]')
        else:
            b, args = v
            nxt = items[k + 1][2] if k + 1 < len(items) and items[k + 1][1] == 'op' else None
            if not is_data and b == 0xB0 and text is not None:
                flush(False)
            elif not is_data and b == 0xB2 and text is not None:
                text += '@'
            elif not is_data and b == 0xB7 and args == b'\x32' and text is not None:
                text += '|'
            elif not is_data and b == 0xB3 and nxt and nxt[0] == 0xAF and text is not None:
                text += '\\'; flush(False); k += 1
            else:
                if text is not None:
                    flush(True)
                lines.append(op_line(b, args))
                if b == 0x2B:
                    lines.append('End20'); k += 1
        k += 1
    flush(False)
    return lines


def dump_scene(d, files, i):
    s, t = split_scene(extract(d, files[i]))
    sid = files[i][0][:4]
    out = [';;///////////////////////////////////////////////////', f'ScenarioStart {sid} {i:04d}']
    out += dump_block(s, True)
    out += ['ScenarioEnd', '']
    out += dump_block(t, False)
    out += ['TextEnd', '']
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('scenes', nargs='+'); ap.add_argument('-o', '--out'); ap.add_argument('--pak', default=sc.DEFAULT_PAK)
    a = ap.parse_args()
    d, files = read_pak(a.pak)
    sel = []
    for want in a.scenes:
        w = want.upper()
        for i, f in enumerate(files):
            sid = f[0][:4].upper()
            if w == 'ALL' or sid == w or (w.endswith('XX') and sid.startswith(w[:-2])):
                sel.append(i)
    lines = []
    for i in sel:
        lines += dump_scene(d, files, i)
    txt = '\r\n'.join(lines) + '\r\n'
    if a.out:
        open(a.out, 'w', encoding='utf-8', newline='').write(txt)
        print(f'wrote {len(sel)} scenes to {a.out}')
    else:
        sys.stdout.buffer.write(txt.encode('utf-8'))


if __name__ == '__main__':
    main()
