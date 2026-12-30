"""exemenu.py - translate the in-engine menu text of the half-width To Heart EXE.

  python exemenu.py dump  [EXE]                       # list every menu text block + references
  python exemenu.py patch IN.exe OUT.exe [--table exe_text_en.txt]

The EXE's menus/messages are glyph-index text blocks in .data:
    [b9 x] [ba yy yy] b6 00  <u16 big-endian glyph>...  [b0] af
referenced by absolute pointers (pointer tables in .data and push/mov immediates in .text).
`patch` encodes the English of exe_text_en.txt with the font's Latin slots, appends all new
blocks in a new `.entxt` section and repoints every reference, so nothing in the original
data (e.g. the name-entry grid that TH_Repack's CompileExeText30 overwrote) is touched.
It also changes a few things in place:
  * the save-slot / album date format  11月19日 4時43分  ->  11/19 4:43
  * Windows strings (window caption, message boxes) to ASCII English
Run it after vwfpatch.py (build.py does).
"""
import argparse, os, re, struct, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from knjfont import latin_slots, MENU_EXTRA
import paths

IMAGE_BASE = 0x400000
REGION = (0x42c700, 0x42d3a0)
ARGS = {0xb6: 1, 0xb9: 1, 0xba: 2}
SECTION_NAME = b'.entxt\0\0'
CHARS = dict(latin_slots(False)); CHARS.update(MENU_EXTRA)

DATE_FMT = {0x2D1DC: (0x06DA, 0x0000),
            0x2D1DE: (0x02E6, CHARS['/']),
            0x2D1E0: (0x06CD, 0x0000),
            0x2D1E4: (0x0403, CHARS[':']),
            0x2D1E6: (0x0786, 0x0000),
            0x2D1E8: (0x0756, 0x0000)}
GRID_OFF, GRID_COLS, GRID_ROWS = 0x2F248, 20, 18
GRID_ORDER = [13, 14, 15, 16, 12, 17, 0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11]
SHADOW_STYLES = {'game': None, '1': 'shadow1', '2': 'shadow2', 'outline': 'outline'}
TEXT_STYLE = 'shadow2'
PARA_GAP = 12
LINE_HEIGHT = 23
PARA_HOOKS = {
    'para_main': (0x1DDD0, '8a9044ef4100ff2495f4ed4100', 'eax', 0xD7 - 0x25,
                  'mov dl, byte ptr [eax + 0x41ef44]\njmp dword ptr [edx*4 + 0x41edf4]',
                  'cmp word ptr [esp + 0x18], 0\njne 0x41ed81\nadd word ptr [0x439c16], {g}',
                  0x41ddff),
    'para_r1': (0x1F0EF, '8a917cf34100ff24953cf34100', 'ecx', 0xD7 - 0x3c,
                'mov dl, byte ptr [ecx + 0x41f37c]\njmp dword ptr [edx*4 + 0x41f33c]',
                'test bp, bp\njne 0x41f0b7\nadd word ptr [0x439c16], {g}', 0x41f114),
    'para_r2': (0x1F48D, '8a91f0f64100ff2495b0f64100', 'ecx', 0xD7 - 0x3c,
                'mov dl, byte ptr [ecx + 0x41f6f0]\njmp dword ptr [edx*4 + 0x41f6b0]',
                'test bp, bp\njne 0x41f45f\nadd dword ptr [esp + 0x1c], {g}', 0x41f4ae),
}
GRID_DROP = set(range(12))
GRID_SYMBOLS = ".,'-!?&()"
GRID_CHECK = {0: 0x0040, 6: 0x0091, 12: 0x0036, 13: 0x0002, 15: 0x001C}

def win_text():
    import rsrcpatch
    return rsrcpatch.load_text('win')


def parse_pe(d):
    pe = struct.unpack_from('<I', d, 0x3C)[0]
    nsec = struct.unpack_from('<H', d, pe + 6)[0]
    opt = pe + 24
    sec_tab = opt + struct.unpack_from('<H', d, pe + 20)[0]
    secs = []
    for i in range(nsec):
        o = sec_tab + 40 * i
        name = d[o:o + 8]
        vsize, rva, rsize, raw = struct.unpack_from('<IIII', d, o + 8)
        secs.append((name, rva, vsize, raw, rsize))
    return pe, nsec, opt, sec_tab, secs


def va2off(secs, va):
    rva = va - IMAGE_BASE
    for name, s_rva, vs, raw, rs in secs:
        if s_rva <= rva < s_rva + max(vs, rs):
            return raw + rva - s_rva
    raise ValueError(hex(va))


def read_block(d, off):
    pre, glyphs, has_b0, p = bytearray(), [], False, off
    while p - off < 200:
        b = d[p]
        if b < 0x20:
            glyphs.append((b << 8) | d[p + 1]); p += 2
        elif b == 0xAF:
            return bytes(pre), glyphs, has_b0, p + 1
        elif b == 0xB0:
            has_b0 = True; p += 1
        elif b in ARGS and not glyphs:
            pre += d[p:p + 1 + ARGS[b]]; p += 1 + ARGS[b]
        else:
            raise ValueError(f'unexpected byte {b:02x} at {p:#x}')
    raise ValueError(f'unterminated block at {off:#x}')


def find_blocks(d, secs):
    out, o = [], va2off(secs, REGION[0])
    end = va2off(secs, REGION[1])
    while o < end:
        if d[o] in (0xB6, 0xB9) and d[o - 1] in (0, 0xAF):
            try:
                pre, g, b0, e = read_block(d, o)
                out.append((o, pre, g, b0)); o = e; continue
            except ValueError:
                pass
        o += 1
    return out


def find_refs(d, secs, vas):
    import capstone
    from capstone import x86
    md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_32)
    md.detail = True
    refs = {v: [] for v in vas}
    text = next(s for s in secs if s[0].startswith(b'.text'))
    for i in range(0x1000, len(d) - 3):
        v = struct.unpack_from('<I', d, i)[0]
        if v not in refs:
            continue
        if text[3] <= i < text[3] + text[4]:
            ok = False
            for back in range(1, 8):
                for ins in md.disasm(d[i - back:i - back + 16], i - back, count=1):
                    if ins.mnemonic not in ('push', 'mov') or not (ins.address < i < ins.address + ins.size):
                        continue
                    for op in ins.operands:
                        if op.type == x86.X86_OP_IMM and (op.imm & 0xFFFFFFFF) == v:
                            ok = True
                        if (op.type == x86.X86_OP_MEM and (op.mem.disp & 0xFFFFFFFF) == v
                                and op.mem.base != 0 and ins.mnemonic == 'mov' and op.size == 1):
                            ok = True
            if not ok:
                continue
        refs[v].append(i)
    return refs


NAME_FIELDS = {'surname': 0x2F1F8, 'given': 0x2F204, 'nickname': 0x2F210,
               'reading': 0x2F21C, 'reading_kana': 0x2F228}
NAME_PAD, NAME_LEN = 0x0102, 6


def load_table(path):
    rows, names = {}, {}
    if not os.path.exists(path):
        return rows, names
    for ln in open(path, encoding='utf-8'):
        ln = ln.rstrip('\r\n')
        if not ln or ln.startswith('#'):
            continue
        parts = ln.split('\t')
        en = parts[1] if len(parts) > 1 else ''
        if parts[0].startswith('name.'):
            if parts[0][5:] not in NAME_FIELDS:
                sys.exit(f'unknown name field {parts[0]} (use {", ".join("name." + k for k in NAME_FIELDS)})')
            names[parts[0][5:]] = en
            continue
        rows[int(parts[0], 16)] = en
    return rows, names


def encode(text, where):
    out = []
    for c in text:
        if c not in CHARS:
            sys.exit(f'{where}: character {c!r} has no glyph (usable: {"".join(sorted(CHARS))})')
        out.append(CHARS[c])
    return out


def wrap_words(glyphs, widths, maxw, where):
    space = CHARS[' ']
    w = lambda gs: sum(widths[g] if g < len(widths) else 11 for g in gs)
    words, cur = [], []
    for g in glyphs:
        if g == space:
            words.append(cur); cur = []
        else:
            cur.append(g)
    words.append(cur)
    lines = [words[0]]
    for word in words[1:]:
        if w(lines[-1] + [space] + word) <= maxw:
            lines[-1] += [space] + word
        else:
            lines.append(word)
    for ln in lines:
        if w(ln) > maxw:
            sys.exit(f'{where}: a word is wider than {maxw} px')
    return lines


def build_block(pre, en, has_b0, where, orig_glyphs=(), wrap=None):
    m = re.match(r'\{x=([0-9a-fA-F]*)\}', en)
    if m:
        en = en[m.end():]
        ops = re.findall(rb'\xb9.|\xba..|\xb6.', pre, re.S)
        ops = [o for o in ops if o[0] != 0xB9]
        if m.group(1):
            ops.insert(0, bytes([0xB9, int(m.group(1), 16)]))
        pre = b''.join(ops)
    glyphs = list(orig_glyphs) if en == '=' else encode(en, where)
    lines = wrap_words(glyphs, *wrap, where) if wrap and en != '=' else [glyphs]
    if wrap and len(lines) > TITLE_LINES:
        sys.exit(f'{where} {en!r}: song title needs {len(lines)} lines, the Music Mode has room for {TITLE_LINES}')
    body = b'\xb0'.join(b''.join(struct.pack('>H', g) for g in ln) for ln in lines)
    return pre + body + (b'\xb0' if has_b0 else b'') + b'\xaf'


def cmd_dump(a):
    sys.stdout.reconfigure(encoding='utf-8')
    import scndump as sd
    d = open(a.exe, 'rb').read()
    *_, secs = parse_pe(d)
    blocks = find_blocks(d, secs)
    refs = find_refs(d, secs, {o + IMAGE_BASE for o, *_ in blocks})
    for o, pre, g, b0 in blocks:
        jp = ''.join(sd.FT[x] if x < len(sd.FT) else '?' for x in g)
        print(f'{o + IMAGE_BASE:06x}\t{pre.hex()}\t{len(refs[o + IMAGE_BASE])} refs\t{jp}')


PAIR_LO, PAIR_HI = 0x02, 0x40
NAME_HOOKS = {
    'blit':   (0x13830, bytes.fromhex('558bec5153'), 'jmp'),
    'type':   (0x1B06F, bytes.fromhex('8b74241883fe05668944743' '07d054689742418'), 'call'),
    'commit': (0x1B0BA, bytes.fromhex('8b8c240c0100008d5424302bd1be060000000fbf040a3d020100007505b8ffff0000'
                                      '66890183c1024e75e7'), 'call+jmp'),
    'ndraw':  (0x1B110, bytes.fromhex('538b5c2408'), 'jmp'),
}
NAME_BUTTONS = {0x1B0F8: (0x41A587, 'nright'), 0x1B0FC: (0x41A5C9, 'ndel')}
from knjfont import NAME_CARET


NAME_LAYOUT = {
    'confirm_surname':  (0x19C71, '8d14cd40010000', 'edx', 0x140, 'esp+0x18', 'esi'),
    'confirm_given':    (0x19CA4, '8d0cc540010000', 'ecx', 0x140, 'esp+0x28', 'esi'),
    'confirm_reading':  (0x19CD0, '8d04d540010000', 'eax', 0x140, 'esp+0x3c', 'esi'),
    'confirm_nickname': (0x19D01, '8d14cd40010000', 'edx', 0x140, 'esp+0x30', 'esi'),
    'save_slot':        (0x166A3, '8d04d510010000', 'eax', 0x110, 'ebp', 'ebx'),
}
JNAME_HOOKS = {0x13E41: ('8d86c0000000', 'jload'), 0x19B4D: ('e87e800000', 'jscreen'),
               0x1EBB2: ('668b3c7d2a994300', 'caps_di'), 0x1F234: ('668b04452a994300', 'caps_ax'),
               0x1F5C7: ('668b04452a994300', 'caps_ax'),
               0x1EB94: ('668b3c7d2c994300', 'caps_di_nick'), 0x1F21B: ('668b04452c994300', 'caps_ax_nick'),
               0x1F5AE: ('668b04452c994300', 'caps_ax_nick')}
SITES = {
    0x41DDF2: '668305169c430017', 0x41DE13: '668305169c430017',
    0x41EC85: '668305169c430017', 0x41ECF4: '668305169c430017',
    0x41F0A4: 'bb17000000', 0x41F299: 'bb17000000',
    0x41F4A9: '83c017', 0x41F4B7: '83c017', 0x41F638: '83c117', 0x41F68F: '83c017',
    0x41A08D: '7409', 0x41A6D9: '740d', 0x41A091: '7405', 0x41A6DD: '7409',
    0x41B3E9: '81fe68010000', 0x41B448: '81fe68010000',
    0x419B83: 'e8488000006a018d5424346a0352e82a03000083c40c83f80175ca',
    0x419BB7: '75ca', 0x419C26: 'e865400000', 0x419C41: '68d2000000', 0x419CB6: '668b',
    0x419D08: '68d2000000',
    0x412947: '68b4000000', 0x412999: '6818010000',
}
MUSIC_ROW = (0x127D0, '568b742408')
SONG_TITLES, NSONGS = 0x2D128, 34
TITLE_X, WRAP_X, TITLE_LINES = 0x150, 592, 2


def exe_code(base_va, bpr):
    import cpatch, vwfpatch
    style = {'outline': {'SHADOW_OUTLINE': 1}, 'shadow1': {'SHADOW_SIZE': 1}}.get(TEXT_STYLE, {'SHADOW_SIZE': 2})
    return cpatch.build(['names.c', 'names.S', 'textfx.c', 'textfx.S', 'music.c'], base_va,
                        defsyms={'width_table': vwfpatch.TABLE_VA},
                        defines={'BPR': bpr, 'PARA_GAP': PARA_GAP, 'NAME_CARET': hex(NAME_CARET),
                                 'LINE_HEIGHT': LINE_HEIGHT, **style})


def install_layout(d, labels):
    for name, (off, orig, *_r) in NAME_LAYOUT.items():
        orig = bytes.fromhex(orig)
        if d[off:off + 7] != orig:
            sys.exit(f'name layout {name}: unexpected bytes at {off:#x}')
        d[off:off + 7] = b'\xe8' + struct.pack('<i', labels[name] - (IMAGE_BASE + off + 5)) + b'\x90\x90'
    if TEXT_STYLE:
        off, orig = 0x13906, bytes.fromhex('9c60fc668b4514')
        if d[off:off + len(orig)] != orig:
            sys.exit(f'outline hook: unexpected bytes at {off:#x}')
        d[off:off + len(orig)] = b'\xe9' + struct.pack('<i', labels['text_style'] - (IMAGE_BASE + off + 5)) + b'\x90\x90'
    for name, (off, orig, *_r) in PARA_HOOKS.items():
        orig = bytes.fromhex(orig)
        if d[off:off + len(orig)] != orig:
            sys.exit(f'paragraph hook {name}: unexpected bytes at {off:#x}')
        d[off:off + len(orig)] = (b'\xe9' + struct.pack('<i', labels[name] - (IMAGE_BASE + off + 5))
                                  + b'\x90' * (len(orig) - 5))
    for off, (orig, name) in JNAME_HOOKS.items():
        orig = bytes.fromhex(orig)
        if d[off:off + len(orig)] != orig:
            sys.exit(f'name hook {name}: unexpected bytes at {off:#x}')
        d[off:off + len(orig)] = (b'\xe8' + struct.pack('<i', labels[name] - (IMAGE_BASE + off + 5))
                                  + b'\x90' * (len(orig) - 5))
    off, orig = MUSIC_ROW[0], bytes.fromhex(MUSIC_ROW[1])
    if d[off:off + len(orig)] != orig:
        sys.exit(f'music row hook: unexpected bytes at {off:#x}')
    d[off:off + 5] = b'\xe9' + struct.pack('<i', labels['music_row'] - (IMAGE_BASE + off + 5))
    import cpatch
    secs = parse_pe(d)[4]
    cpatch.apply_sites(d, 'exemenu_sites.S', {a: bytes.fromhex(h) for a, h in SITES.items()},
                       lambda va: va2off(secs, va), 'exemenu', {'LINE_HEIGHT': LINE_HEIGHT})

def install_name_hooks(d, labels):
    for name, (off, orig, kind) in NAME_HOOKS.items():
        if d[off:off + len(orig)] != orig:
            sys.exit(f'name hook {name}: unexpected bytes at {off:#x}')
        va = IMAGE_BASE + off
        rel = labels[name] - (va + 5)
        op = b'\xe9' if kind == 'jmp' else b'\xe8'
        patch = op + struct.pack('<i', rel)
        if kind == 'call+jmp':
            patch += b'\xeb' + bytes([len(orig) - 7])
        d[off:off + len(orig)] = patch + b'\x90' * (len(orig) - len(patch))
    for off, (orig, name) in NAME_BUTTONS.items():
        if struct.unpack_from('<I', d, off)[0] != orig:
            sys.exit(f'name button {name}: unexpected jump table entry at {off:#x}')
        struct.pack_into('<I', d, off, labels[name])


def pack_name(glyphs):
    n = len(glyphs)
    if n <= NAME_LEN:
        return glyphs
    singles = 2 * NAME_LEN - n
    rest = glyphs[singles:]
    if n > 2 * NAME_LEN or not all(PAIR_LO <= g < PAIR_HI for g in rest):
        return glyphs
    return glyphs[:singles] + [0x8000 | rest[i] << 7 | rest[i + 1] for i in range(0, len(rest), 2)]


def next_rva(d):
    opt = parse_pe(d)[2]
    sec_align = struct.unpack_from('<I', d, opt + 32)[0]
    return (struct.unpack_from('<I', d, opt + 56)[0] + sec_align - 1) // sec_align * sec_align


def add_section(d, name, data, characteristics=0xC0000040):
    pe, nsec, opt, sec_tab, secs = parse_pe(d)
    new_hdr = sec_tab + 40 * nsec
    if new_hdr + 40 > min(s[3] for s in secs) or any(d[new_hdr:new_hdr + 40]):
        sys.exit('no room for another section header')
    sec_align = struct.unpack_from('<I', d, opt + 32)[0]
    file_align = struct.unpack_from('<I', d, opt + 36)[0]
    rva = struct.unpack_from('<I', d, opt + 56)[0]
    rva = (rva + sec_align - 1) // sec_align * sec_align
    raw = (len(d) + file_align - 1) // file_align * file_align
    d += b'\0' * (raw - len(d))
    rsize = (len(data) + file_align - 1) // file_align * file_align
    d += data + b'\0' * (rsize - len(data))
    vsize = (len(data) + sec_align - 1) // sec_align * sec_align
    d[new_hdr:new_hdr + 40] = name + struct.pack('<IIIIIIHHI', len(data), rva, rsize, raw, 0, 0, 0, 0, characteristics)
    struct.pack_into('<H', d, pe + 6, nsec + 1)
    struct.pack_into('<I', d, opt + 56, rva + vsize)
    return IMAGE_BASE + rva


def cmd_patch(a):
    global TEXT_STYLE, PARA_GAP, LINE_HEIGHT
    TEXT_STYLE = SHADOW_STYLES[a.shadow]
    PARA_GAP = a.para_gap
    LINE_HEIGHT = a.line_height
    d = bytearray(open(a.input, 'rb').read())
    pe, nsec, opt, sec_tab, secs = parse_pe(d)
    if any(s[0] == SECTION_NAME for s in secs):
        sys.exit('already has .entxt - patch the EXE before exemenu, not after')
    table, names = load_table(a.table)
    blocks = {o + IMAGE_BASE: (o, pre, g, b0) for o, pre, g, b0 in find_blocks(d, secs)}
    todo = {va: en for va, en in table.items() if en != ''}
    for va in todo:
        if va not in blocks:
            try:
                o = va2off(secs, va); blocks[va] = (o, *read_block(d, o)[:3])
            except ValueError:
                pass
    missing = [hex(v) for v in todo if v not in blocks]
    if missing:
        sys.exit('not a text block in this EXE: ' + ', '.join(missing))
    skip = {va: blocks[va][1].index(b'\xb6') for va in todo if b'\xb6' in blocks[va][1]}
    inner = {va + k: va for va, k in skip.items() if k}
    refs = find_refs(d, secs, set(todo) | set(inner))
    import vwfpatch
    if vwfpatch.find_section(d) is None:
        sys.exit('run vwfpatch.py first (the letter-pair code uses its width table)')
    wt = vwfpatch.find_section(d) + vwfpatch.TABLE_OFF
    widths = bytes(d[wt:wt + vwfpatch.NGLYPH_TABLE])
    titles = {struct.unpack_from('<I', d, SONG_TITLES + 4 * i)[0] for i in range(NSONGS)}
    blob, newva, unref = bytearray(), {}, []
    for va, en in sorted(todo.items()):
        o, pre, g, b0 = blocks[va]
        inner_refs = [r for iv, v in inner.items() if v == va for r in refs[iv]]
        if not refs[va] and not inner_refs:
            unref.append(hex(va)); continue
        newva[va] = len(blob)
        blk = build_block(pre, en, b0, hex(va), g, (widths, WRAP_X - TITLE_X) if va in titles else None)
        if inner_refs:
            newva[('inner', va)] = len(blob) + blk.index(b'\xb6')
            refs[('inner', va)] = inner_refs
        blob += blk
    sec_va = IMAGE_BASE + next_rva(d)
    bpr = d[0x13921]
    code, labels = exe_code(sec_va, bpr)
    if add_section(d, SECTION_NAME, code + bytes(blob), 0xE0000060) != sec_va:
        sys.exit('.entxt placed at an unexpected RVA')
    base = sec_va + len(code)
    install_name_hooks(d, labels)
    install_layout(d, labels)
    import rsrcpatch
    opt_ = parse_pe(d)[2]
    sec_align = struct.unpack_from('<I', d, opt_ + 32)[0]
    rs_rva = (struct.unpack_from('<I', d, opt_ + 56)[0] + sec_align - 1) // sec_align * sec_align
    rs, left = rsrcpatch.build(d, rs_rva)
    if add_section(d, b'.rsrcen\0', rs) != IMAGE_BASE + rs_rva:
        sys.exit('resource section placed at an unexpected RVA')
    struct.pack_into('<II', d, opt_ + 96 + 2 * 8, rs_rva, len(rs))
    n = 0
    for va, rel in newva.items():
        for r in refs[va]:
            struct.pack_into('<I', d, r, base + rel); n += 1
    for off, (old, new) in DATE_FMT.items():
        if struct.unpack_from('>H', d, off)[0] != old:
            sys.exit(f'date table: unexpected glyph at {off:#x}')
        struct.pack_into('>H', d, off, new)
    fmt_old = b'%c%c%!2d%c%c%!2d%c%c%!2d%c%c%!2d%c%c%c\0\0'
    fmt_new = b'%c%c%!2d%c%c%!2d%c%c%!2d%c%c%!02d%c%c%c\0'
    if d[0x2D600:0x2D600 + len(fmt_old)] != fmt_old:
        sys.exit('save-slot date format string not at 0x2D600')
    d[0x2D600:0x2D600 + len(fmt_new)] = fmt_new
    if names.get('given'):
        names['reading'] = names['reading_kana'] = names['given']
    for field, text in names.items():
        if not text:
            continue
        g = pack_name(encode(text, 'name.' + field))
        if len(g) > NAME_LEN:
            sys.exit(f'name.{field} {text!r}: does not fit in {NAME_LEN} cells (up to 12 letters A-Z a-z 0-9)')
        struct.pack_into(f'>{NAME_LEN}H', d, NAME_FIELDS[field], *(g + [NAME_PAD] * (NAME_LEN - len(g))))
    if names.get('reading') and not names.get('reading_kana'):
        g = pack_name(encode(names['reading'], 'name.reading'))
        struct.pack_into(f'>{NAME_LEN}H', d, NAME_FIELDS['reading_kana'], *(g + [NAME_PAD] * (NAME_LEN - len(g))))
    rows = [bytes(d[GRID_OFF + r * GRID_COLS * 2: GRID_OFF + (r + 1) * GRID_COLS * 2]) for r in range(GRID_ROWS)]
    for r, g in GRID_CHECK.items():
        if struct.unpack_from('>H', rows[r], 0)[0] != g:
            sys.exit(f'name-entry grid: row {r} does not start with glyph {g:#x}')
    rows[17] = b''.join(struct.pack('>H', CHARS[c]) for c in GRID_SYMBOLS.ljust(GRID_COLS))
    blank = bytes(GRID_COLS * 2)
    d[GRID_OFF:GRID_OFF + GRID_ROWS * GRID_COLS * 2] = b''.join(
        blank if r in GRID_DROP else rows[r] for r in GRID_ORDER)
    data = next(s for s in secs if s[0].startswith(b'.data'))
    WIN_TEXT = win_text()
    for jp, en in WIN_TEXT:
        key = jp.encode('cp932')
        hits = [m.start() for m in re.finditer(re.escape(key), bytes(d[data[3]:data[3] + data[4]]))]
        if len(hits) != 1:
            sys.exit(f'Windows string {jp!r}: found {len(hits)} times')
        start = end = data[3] + hits[0]
        while d[start - 1]:
            start -= 1
        while d[end]:
            end += 1
        room = ((end + 1 + 3) & ~3) - 1
        if any(d[end:room + 1]):
            room = end
        b = en.encode('ascii')
        if len(b) > room - start:
            sys.exit(f'{en!r} longer than the {room - start} bytes available at {start:#x}')
        d[start:room + 1] = b + b'\0' * (room + 1 - start - len(b))
    open(a.output, 'wb').write(d)
    print(f'wrote {a.output}: {sum(1 for k in newva if not isinstance(k, tuple))} menu strings in .entxt at {base:#x} ({len(blob)} bytes), '
          f'{n} references repointed, date format 11/19 4:43, name grid opens on A-Z, '
          f'{len(WIN_TEXT)} Windows strings')
    print(f'  Win32 menu bar/dialogs translated (resources at {IMAGE_BASE + rs_rva:#x})')
    if left:
        print('  resource strings left untranslated: ' + ', '.join(map(repr, left)))
    if unref:
        print('  no reference found (left Japanese): ' + ', '.join(unref))


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sp = p.add_subparsers(dest='cmd', required=True)
    x = sp.add_parser('dump'); x.add_argument('exe', nargs='?', default=paths.HALF_EXE)
    x.set_defaults(f=cmd_dump)
    y = sp.add_parser('patch'); y.add_argument('input'); y.add_argument('output')
    y.add_argument('--table', default=paths.EXE_TEXT)
    y.add_argument('--para-gap', type=int, default=12, help='extra pixels for opcode D7 (paragraph break)')
    y.add_argument('--line-height', type=int, default=23, help='row step of the text in px (game: 23)')
    y.add_argument('--shadow', choices=list(SHADOW_STYLES), default='2',
                   help='text shadow: game (original 1 px at +2,+2), 1, 2 (drop shadow block size), outline')
    y.set_defaults(f=cmd_patch)
    a = p.parse_args(); a.f(a)


if __name__ == '__main__':
    main()
