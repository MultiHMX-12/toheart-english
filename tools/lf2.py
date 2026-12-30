"""lf2.py - Leaf LF2 image (LEAF256) <-> PNG, plus putting it back into LVNS3DAT.PAK.

  python lf2.py export  FILE.LF2|PAK:NAME out.png         # e.g. ../LVNS3/LVNS3DAT.PAK:OP_NAME.LF2
  python lf2.py import  in.png  ref.LF2  out.LF2           # re-encode with ref's header/palette
  python lf2.py replace PAK NAME new.LF2                   # swap one entry in a LEAFPACK (backup .lf2bak)

Format (verified on OP_NAME.LF2 / OC_*.LF2 / TITLE.LF2):
  0x00 "LEAF256\\0"   0x08 u16 x   0x0A u16 y   0x0C u16 width   0x0E u16 height
  0x12 u8 transparent palette index   0x16 u8 palette size n   0x18 n*3 bytes palette (B,G,R)
  then the w*h 8-bit pixels, rows stored bottom-up, compressed with the same NOT-ed LZSS as the
  scenes (ring 4096, starts at 0xFEE). `import` only uses colours from the reference palette
  (nearest match), so the result keeps working with the game's palette handling.
"""
import argparse, os, shutil, struct, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from leafpak import read_pak, extract, lzs2, dec, KEY


def parse(b):
    if b[:8] != b'LEAF256\0':
        sys.exit('not an LF2 (LEAF256) file')
    x, y, w, h = struct.unpack_from('<4H', b, 8)
    trans, npal = b[0x12], b[0x16] or 256
    pal = [(b[0x18 + 3 * i + 2], b[0x18 + 3 * i + 1], b[0x18 + 3 * i]) for i in range(npal)]
    data = lzs2(b[0x18 + 3 * npal:], w * h)
    rows = [data[r * w:(r + 1) * w] for r in range(h)][::-1]
    return dict(x=x, y=y, w=w, h=h, trans=trans, pal=pal, rows=rows, head=b[:0x18 + 3 * npal])


def lzss_encode(raw):
    ring = bytearray(0x1000)
    pos = 0xFEE
    out, i, n = bytearray(), 0, len(raw)
    hist = {}
    while i < n:
        flag_at = len(out); out.append(0); flag = 0
        for bit in range(8):
            if i >= n:
                break
            best_len, best_off = 0, 0
            key = bytes(raw[i:i + 3])
            if len(key) == 3:
                for j in reversed(hist.get(key, [])[-64:]):
                    if i - j >= 0x1000 - 18:
                        continue
                    L = 0
                    while L < 18 and i + L < n and raw[j + L] == raw[i + L]:
                        L += 1
                    if L > best_len:
                        best_len, best_off = L, j
                        if L == 18:
                            break
            if best_len >= 3:
                ring_pos = (0xFEE + best_off) & 0xFFF
                v = (ring_pos << 4) | (best_len - 3)
                out += bytes([~v & 0xFF, ~(v >> 8) & 0xFF])
                step = best_len
            else:
                flag |= 0x80 >> bit
                out.append(~raw[i] & 0xFF)
                step = 1
            for k in range(step):
                if i + k + 3 <= n:
                    hist.setdefault(bytes(raw[i + k:i + k + 3]), []).append(i + k)
            i += step
        out[flag_at] = ~flag & 0xFF
    return bytes(out)


def load_any(src):
    if ':' in src[2:]:
        pak, name = src.rsplit(':', 1)
        d, files = read_pak(pak)
        f = next((f for f in files if f[0].upper() == name.upper()), None)
        if f is None:
            sys.exit(f'{name} not in {pak}')
        return extract(d, f)
    return open(src, 'rb').read()


def cmd_export(a):
    from PIL import Image
    im = parse(load_any(a.src))
    img = Image.new('P', (im['w'], im['h']))
    img.putpalette([c for rgb in im['pal'] for c in rgb] + [0] * (768 - 3 * len(im['pal'])))
    img.putdata([p for r in im['rows'] for p in r])
    img.save(a.out)
    print(f"{a.out}: {im['w']}x{im['h']} at ({im['x']},{im['y']}), {len(im['pal'])} colours, transparent index {im['trans']}")


def cmd_import(a):
    from PIL import Image
    ref = parse(load_any(a.ref))
    img = Image.open(a.png).convert('RGB')
    if img.size != (ref['w'], ref['h']):
        sys.exit(f"image must be {ref['w']}x{ref['h']} like the reference")
    pal = ref['pal']
    cache = {}

    def nearest(c):
        if c not in cache:
            cache[c] = min(range(len(pal)), key=lambda i: sum((pal[i][k] - c[k]) ** 2 for k in range(3)))
        return cache[c]
    px = img.load()
    rows = [bytes(nearest(px[x, y]) for x in range(ref['w'])) for y in range(ref['h'])]
    raw = b''.join(rows[::-1])
    out = ref['head'] + lzss_encode(raw)
    if lzs2(out[len(ref['head']):], len(raw)) != raw:
        sys.exit('internal error: LZSS round trip failed')
    open(a.out, 'wb').write(out)
    print(f'wrote {a.out} ({len(out)} bytes)')


def cmd_replace(a):
    pak = bytearray(open(a.pak, 'rb').read())
    n = struct.unpack_from('<H', pak, 8)[0]
    t0 = len(pak) - 24 * n
    tbl = bytearray(dec(pak[t0:]))
    names = [bytes(tbl[i * 24:i * 24 + 12]).rstrip(b'\0') for i in range(n)]
    want = a.name.upper().replace('.', '').encode()
    idx = next((i for i, nm in enumerate(names) if nm.replace(b'\0', b'').replace(b' ', b'').upper() == want), None)
    if idx is None:
        sys.exit(f'{a.name} not found in {a.pak}')
    new = open(a.file, 'rb').read()
    shutil.copy2(a.pak, a.pak + '.lf2bak')
    data = bytearray(pak[:t0])
    pos = len(data)
    data += bytes((b + KEY[i % 11]) & 0xFF for i, b in enumerate(new))
    struct.pack_into('<II', tbl, idx * 24 + 12, pos, len(new))
    data += bytes((b + KEY[i % 11]) & 0xFF for i, b in enumerate(tbl))
    open(a.pak, 'wb').write(data)
    print(f'replaced {a.name} in {a.pak} (backup {a.pak}.lf2bak)')


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sp = p.add_subparsers(dest='cmd', required=True)
    e = sp.add_parser('export'); e.add_argument('src'); e.add_argument('out'); e.set_defaults(f=cmd_export)
    i = sp.add_parser('import'); i.add_argument('png'); i.add_argument('ref'); i.add_argument('out'); i.set_defaults(f=cmd_import)
    r = sp.add_parser('replace'); r.add_argument('pak'); r.add_argument('name'); r.add_argument('file'); r.set_defaults(f=cmd_replace)
    a = p.parse_args(); a.f(a)


if __name__ == '__main__':
    main()
