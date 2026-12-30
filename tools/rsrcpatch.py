"""rsrcpatch.py - translate the Win32 menu bar and dialogs of the To Heart EXE.

Used by exemenu.py. The resource tree is re-serialized (with translated MENU and DIALOG
resources) into a new section, and the PE resource data directory is pointed at it; the old
.rsrc stays in the file unused. Strings are replaced by exact match (rsrc_en.tsv, menu rows);
`rsrcpatch.py list EXE` prints every menu/dialog string.
"""
import struct, sys

TRANSLATE = {'ＭＳ Ｐゴシック': 'MS Shell Dlg'}


def load_text(kind, path=None):
    import os
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import paths
    path = path or paths.RSRC_TEXT
    if not os.path.exists(path):
        return []
    un = lambda t: t.replace('\\n', '\n').replace('\\t', '\t').replace('\\\\', '\\')
    out = []
    for ln in open(path, encoding='utf-8').read().splitlines():
        f = ln.split('\t')
        if ln.startswith('#') or len(f) < 3 or f[0] != kind or not f[2]:
            continue
        out.append((un(f[1]), un(f[2])))
    return out


RT_MENU, RT_DIALOG = 4, 5


def _sz(b, p):
    e = p
    while b[e:e + 2] != b'\0\0':
        e += 2
    return b[p:e].decode('utf-16le'), e + 2


def _sz_or_ord(b, p):
    if b[p:p + 2] == b'\xff\xff':
        return struct.unpack_from('<H', b, p + 2)[0], p + 4
    return _sz(b, p)


def _w_sz_or_ord(v):
    if isinstance(v, int):
        return b'\xff\xff' + struct.pack('<H', v)
    return v.encode('utf-16le') + b'\0\0'


def _tr(s, seen):
    if isinstance(s, str) and s:
        seen.append(s)
        return _table().get(s, s)
    return s


_TABLE = None


def _table():
    global _TABLE
    if _TABLE is None:
        _TABLE = {**dict(load_text('menu')), **TRANSLATE}
    return _TABLE


WINDOW_SIZES = [(0x9c41, '320 x 240'), (0x9c42, '480 x 360'), (0x9c43, '640 x 480'),
                (0x9c44, '800 x 600'), (0x9c45, '960 x 720'), (0x9c46, '1024 x 768'),
                (0x9c47, '1280 x 960'), (0x9c48, '1600 x 1200')]


def menu(b, seen):
    ver, hdr = struct.unpack_from('<HH', b, 0)
    if ver != 0:
        raise ValueError('MENUEX not supported')
    out = bytearray(b[:4 + hdr]); p = 4 + hdr
    while p < len(b):
        flags = struct.unpack_from('<H', b, p)[0]
        if not flags & 0x10 and struct.unpack_from('<H', b, p + 2)[0] == 0x9c43:
            s, p = _sz(b, p + 4); seen.append(s)
            for k, (mid, label) in enumerate(WINDOW_SIZES):
                f = flags & 0x80 if k == len(WINDOW_SIZES) - 1 else 0
                out += struct.pack('<HH', f, mid) + label.encode('utf-16le') + b'\0\0'
            continue
        out += b[p:p + 2]; p += 2
        if not flags & 0x10:
            out += b[p:p + 2]; p += 2
        s, p = _sz(b, p)
        out += _tr(s, seen).encode('utf-16le') + b'\0\0'
    return bytes(out)


def dialog(b, seen):
    if struct.unpack_from('<I', b, 0)[0] == 0xFFFF0001:
        raise ValueError('DIALOGEX not supported')
    style, ex, n, x, y, cx, cy = struct.unpack_from('<IIHhhhh', b, 0)
    p = 18
    mnu, p = _sz_or_ord(b, p); cls, p = _sz_or_ord(b, p); title, p = _sz(b, p)
    out = bytearray(b[:18]) + _w_sz_or_ord(mnu) + _w_sz_or_ord(cls) + _w_sz_or_ord(_tr(title, seen))
    if style & 0x40:
        pt = b[p:p + 2]; face, p = _sz(b, p + 2)
        out += pt + _w_sz_or_ord(_tr(face, seen))
    for _ in range(n):
        p = (p + 3) & ~3
        out += b'\0' * (-len(out) % 4)
        out += b[p:p + 18]; p += 18
        c, p = _sz_or_ord(b, p); t, p = _sz_or_ord(b, p)
        extra = struct.unpack_from('<H', b, p)[0]
        out += _w_sz_or_ord(c) + _w_sz_or_ord(_tr(t, seen)) + b[p:p + 2 + extra]
        p += 2 + extra
    return bytes(out)


def _read_tree(pe):
    tree = []
    for t in pe.DIRECTORY_ENTRY_RESOURCE.entries:
        tk = t.id if t.name is None else str(t.name)
        names = []
        for n in t.directory.entries:
            nk = n.id if n.name is None else str(n.name)
            langs = []
            for l in n.directory.entries:
                e = l.data.struct
                langs.append((l.id, pe.get_data(e.OffsetToData, e.Size), e.CodePage))
            names.append((nk, langs))
        tree.append((tk, names))
    return tree


def _serialize(tree, base_rva):
    def order(items):
        named = sorted([i for i in items if isinstance(i[0], str)], key=lambda i: i[0].upper())
        ids = sorted([i for i in items if isinstance(i[0], int)], key=lambda i: i[0])
        return named + ids
    dirs = []
    root = order(tree)
    level2 = [order(names) for _, names in root]
    level3 = [[order(langs) for _, langs in l2] for l2 in level2]
    dsize = lambda n: 16 + 8 * n
    off = dsize(len(root))
    l2_off = []
    for l2 in level2:
        l2_off.append(off); off += dsize(len(l2))
    l3_off = []
    for grp in level3:
        row = []
        for l3 in grp:
            row.append(off); off += dsize(len(l3))
        l3_off.append(row)
    strings, str_off = bytearray(), {}
    def name_ref(k):
        if k not in str_off:
            str_off[k] = len(strings)
            strings.extend(struct.pack('<H', len(k)) + k.encode('utf-16le'))
            strings.extend(b'\0' * (len(strings) % 2))
        return k
    for k, _ in root:
        if isinstance(k, str): name_ref(k)
    for l2 in level2:
        for k, _ in l2:
            if isinstance(k, str): name_ref(k)
    strings_at = off; off += len(strings); off = (off + 3) & ~3
    entries_at = off
    leaves = [leaf for grp in level3 for l3 in grp for leaf in l3]
    off += 16 * len(leaves); off = (off + 7) & ~7
    data_at, blobs, pos = off, bytearray(), []
    for _, data, _ in leaves:
        pos.append(data_at + len(blobs)); blobs += data; blobs += b'\0' * (-len(blobs) % 8)
    out = bytearray(data_at) + blobs

    def write_dir(at, items, child):
        n_named = sum(1 for i in items if isinstance(i[0], str))
        struct.pack_into('<IIHHHH', out, at, 0, 0, 0, 0, n_named, len(items) - n_named)
        for i, it in enumerate(items):
            k = it[0]
            nm = (0x80000000 | (strings_at + str_off[k])) if isinstance(k, str) else k
            struct.pack_into('<II', out, at + 16 + 8 * i, nm, child(i))
    write_dir(0, root, lambda i: 0x80000000 | l2_off[i])
    li = 0
    for a, l2 in enumerate(level2):
        write_dir(l2_off[a], l2, lambda i, a=a: 0x80000000 | l3_off[a][i])
        for b_, l3 in enumerate(level3[a]):
            first = li
            write_dir(l3_off[a][b_], l3, lambda i, first=first: entries_at + 16 * (first + i))
            li += len(l3)
    out[strings_at:strings_at + len(strings)] = strings
    for i, (_, data, cp) in enumerate(leaves):
        struct.pack_into('<IIII', out, entries_at + 16 * i, base_rva + pos[i], len(data), cp, 0)
    return bytes(out)


def build(exe_bytes, base_rva):
    import pefile
    pe = pefile.PE(data=bytes(exe_bytes))
    tree = _read_tree(pe)
    seen = []
    for tk, names in tree:
        for i, (nk, langs) in enumerate(names):
            if nk == 'DEBUG_MENU':
                continue
            for j, (lang, data, cp) in enumerate(langs):
                if tk == RT_MENU:
                    langs[j] = (lang, menu(data, seen), cp)
                elif tk == RT_DIALOG:
                    langs[j] = (lang, dialog(data, seen), cp)
    left = [s for s in seen if s not in _table() and any(ord(c) > 0x7f for c in s)]
    return _serialize(tree, base_rva), left


if __name__ == '__main__':
    import pefile
    sys.stdout.reconfigure(encoding='utf-8')
    pe = pefile.PE(sys.argv[2] if len(sys.argv) > 2 else sys.argv[1])
    seen = []
    for tk, names in _read_tree(pe):
        for nk, langs in names:
            for lang, data, cp in langs:
                if tk == RT_MENU: menu(data, seen)
                if tk == RT_DIALOG: dialog(data, seen)
    for s in seen:
        print(repr(s), '->', repr(_table().get(s, '(unchanged)')))
