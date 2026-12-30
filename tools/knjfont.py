"""knjfont.py - build / edit To Heart (LVNS3) KNJ fonts from TTF/OTF or BMP/PNG sheets.

KNJ format: 2769 glyphs, 24x24 px, 1 bit per pixel (MSB = leftmost, 1 = ink),
3 bytes per row, 72 bytes per glyph, no header. The text index 0 (space) has no
stored glyph, so KNJ cell = text index - 1 (text index = the u16 written in the scene
text, see tools/headers/fonttable.h; e.g. 'A' = text 0x02 = KNJ cell 1).
  * LVNS3_0N.KNJ (font slots 1-7, picked in-game via "Change font" / registry FontNo)
    are plain glyph data.
  * KNJ_ALL.KNJ inside LVNS3DAT.PAK (FontNo 0, "Leaf original") is the same data
    encrypted with the LEAFPACK key.

Commands (run `python knjfont.py <cmd> -h` for options):
  export  SRC OUT.png|bmp            dump every glyph to an editable sheet (24x24 cells)
  latin   SRC OUT.png|bmp            dump only the glyphs the English script uses, labelled
  import  SHEET --base SRC -o OUT    read an edited full sheet back into a KNJ
  ttf     FONT.ttf|otf --base SRC -o OUT   render Latin glyphs from a TTF/OTF into the slots
  install KNJ --slot N --game DIR    copy to DIR/LVNS3_0N.KNJ  (N=1..7)
  install KNJ --pak LVNS3DAT.PAK     write into the PAK's KNJ_ALL.KNJ (backup made once)
  preview KNJ "some text" OUT.png    render text the way the stock 24px engine spaces it

SRC/--base may be a .KNJ file or a LVNS3DAT.PAK (its KNJ_ALL.KNJ is used).
"""
import argparse, os, shutil, struct, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from leafpak import read_pak, KEY

GW = GH = 24
BPR = 3
BPG = 72
NGLYPH = 2769

CHARMAP = {' ': 0x00}
CHARMAP.update({chr(ord('A') + i): 0x02 + i for i in range(26)})
CHARMAP.update({chr(ord('a') + i): 0x1C + i for i in range(26)})
CHARMAP.update({chr(ord('0') + i): 0x36 + i for i in range(10)})
CHARMAP.update({'(': 0xE7, ')': 0xE8, '?': 0xE9, '!': 0xEA, ':': 0xEB, '-': 0xEC,
                '.': 0xF1, ',': 0xF2, "'": 0xA8D, '*': 0xA9B, '"': 0xAA7, '%': 0xA9A,
                '…': 0xF5})
EXTENDED = {'/': 0x4C, 'á': 0x4D, 'í': 0x4E, 'ú': 0x4F, 'é': 0x50, 'ó': 0x51, 'ñ': 0x52,
            'Á': 0x53, 'Í': 0x54, 'Ú': 0x55, 'É': 0x56, 'Ó': 0x57, 'Ñ': 0x58, '¡': 0x59,
            '¿': 0x5A}
FIXED_GLYPHS = {'♥': 0x100}
MENU_EXTRA = {'/': 0xA98, '&': 0xA94}
NAME_CARET = 0xACE


def load_knj(src):
    if src.upper().endswith('.PAK'):
        d, files = read_pak(src)
        e = next(x for x in files if x[0].upper().startswith('KNJ_ALL'))
        raw = d[e[1]:e[1] + e[2]]
        data = bytes((b - KEY[i % 11]) & 0xff for i, b in enumerate(raw))
    else:
        data = open(src, 'rb').read()
    if len(data) != NGLYPH * BPG:
        sys.exit(f'{src}: {len(data)} bytes, expected {NGLYPH * BPG} (2769 glyphs of 24x24). '
                 'LVNS3_01.KNJ / KNJ_ALL_WORKING use the experimental half-width layout and are not supported as a base.')
    return bytearray(data)


def glyph_to_rows(data, idx):
    g = data[idx * BPG:(idx + 1) * BPG]
    return [[(int.from_bytes(g[y * BPR:(y + 1) * BPR], 'big') >> (GW - 1 - x)) & 1 for x in range(GW)] for y in range(GH)]


def rows_to_glyph(rows):
    out = bytearray()
    for y in range(GH):
        v = 0
        for x in range(GW):
            v = (v << 1) | (1 if rows[y][x] else 0)
        out += v.to_bytes(BPR, 'big')
    return out


def set_glyph(data, idx, rows):
    data[idx * BPG:(idx + 1) * BPG] = rows_to_glyph(rows)


def need_pil():
    try:
        from PIL import Image, ImageDraw, ImageFont
        return Image, ImageDraw, ImageFont
    except ImportError:
        sys.exit('Pillow is required: python -m pip install --user pillow')


def cmd_export(a):
    Image, _, _ = need_pil()
    data = load_knj(a.src)
    cols = a.cols
    rows_n = (NGLYPH + cols - 1) // cols
    img = Image.new('L', (cols * GW, rows_n * GH), 0)
    px = img.load()
    for i in range(NGLYPH):
        ox, oy = (i % cols) * GW, (i // cols) * GH
        for y, row in enumerate(glyph_to_rows(data, i)):
            for x, b in enumerate(row):
                if b:
                    px[ox + x, oy + y] = 255
    img.save(a.out)
    print(f'wrote {a.out}: {cols} columns x {rows_n} rows of 24x24 cells, white ink on black. '
          f'Cell k (text index k+1) is at column k%{cols}, row k//{cols}. Edit, then: knjfont.py import {a.out} --base {a.src} --cols {cols}')


def cmd_import(a):
    Image, _, _ = need_pil()
    data = load_knj(a.base)
    img = Image.open(a.sheet).convert('L')
    cols = a.cols
    if img.width != cols * GW:
        sys.exit(f'sheet width {img.width} != {cols} x 24; pass the --cols used when exporting')
    px = img.load()
    changed = 0
    for i in range(NGLYPH):
        ox, oy = (i % cols) * GW, (i // cols) * GH
        if oy + GH > img.height:
            break
        rows = [[(px[ox + x, oy + y] >= a.threshold) != a.invert for x in range(GW)] for y in range(GH)]
        new = rows_to_glyph(rows)
        if new != data[i * BPG:(i + 1) * BPG]:
            changed += 1
            data[i * BPG:(i + 1) * BPG] = new
    open(a.out, 'wb').write(data)
    print(f'wrote {a.out} ({changed} glyphs changed)')


def latin_slots(extended):
    m = dict(CHARMAP)
    m.update(MENU_EXTRA)
    if extended:
        m.update(EXTENDED)
    return m


def cmd_latin(a):
    Image, ImageDraw, _ = need_pil()
    data = load_knj(a.src)
    m = latin_slots(a.extended)
    items = list(m.items())
    cols = 16
    cw, ch = GW * a.zoom + 4, GH * a.zoom + 16
    img = Image.new('L', (cols * cw, ((len(items) + cols - 1) // cols) * ch), 96)
    dr = ImageDraw.Draw(img)
    for k, (c, idx) in enumerate(items):
        ox, oy = (k % cols) * cw + 2, (k // cols) * ch + 14
        dr.text((ox, oy - 13), f'{c if c != " " else "sp"} {idx:03X}', fill=255)
        if idx == 0:
            continue
        for y, row in enumerate(glyph_to_rows(data, idx - 1)):
            for x, b in enumerate(row):
                dr.rectangle([ox + x * a.zoom, oy + y * a.zoom, ox + (x + 1) * a.zoom - 1, oy + (y + 1) * a.zoom - 1], fill=255 if b else 0)
    img.save(a.out)
    print(f'wrote {a.out}: {len(items)} glyphs used by the English script (label = char + glyph index)')


def vertical_origin(font, chars, S):
    top = min(font.getbbox(c)[1] for c in chars if c.strip())
    bot = max(font.getbbox(c)[3] for c in chars if c.strip())
    return (GH * S - (bot - top)) / 2 - top, (bot - top) / S


def render_char(font, c, a, Image, ImageDraw, y):
    S = 8 if a.antialias_threshold else 1
    cell = Image.new('L', (GW * S, GH * S), 0)
    dr = ImageDraw.Draw(cell)
    adv = font.getlength(c)
    if a.align == 'center':
        x = (GW * S - adv) / 2
    else:
        x = a.left * S
    dr.text((x + a.dx * S, y + a.dy * S), c, font=font, fill=255,
            stroke_width=a.bold * S if a.bold else 0, stroke_fill=255)
    if S > 1:
        cell = cell.resize((GW, GH), Image.LANCZOS)
    px = cell.load()
    return [[px[x, y] >= a.threshold for x in range(GW)] for y in range(GH)]


def cmd_ttf(a):
    Image, ImageDraw, ImageFont = need_pil()
    data = load_knj(a.base)
    S = 8 if a.antialias_threshold else 1
    font = ImageFont.truetype(a.font, a.size * S)
    m = latin_slots(a.extended)
    only = set(a.chars) if a.chars else None
    y, h = vertical_origin(font, [c for c in CHARMAP if c != '…'], S)
    print(f'ink height across A-z/0-9/punctuation: {h:.1f}px of 24')
    if h > GH:
        print(f'warning: glyphs taller than the 24px cell, tops/descenders will clip. Try --size {int(a.size * GH / h)}')
    n = 0
    for c, idx in m.items():
        if only is not None and c not in only:
            continue
        if idx == 0:
            continue
        set_glyph(data, idx - 1, render_char(font, c, a, Image, ImageDraw, y))
        n += 1
    open(a.out, 'wb').write(data)
    print(f'wrote {a.out}: {n} glyphs rendered from {os.path.basename(a.font)} at size {a.size}')


def cmd_install(a):
    data = open(a.knj, 'rb').read()
    if len(data) != NGLYPH * BPG:
        sys.exit('not a 24x24 KNJ')
    if a.slot:
        dst = os.path.join(a.game, f'LVNS3_{a.slot:02d}.KNJ')
        if os.path.exists(dst) and not os.path.exists(dst + '.bak'):
            shutil.copy2(dst, dst + '.bak')
        shutil.copy2(a.knj, dst)
        print(f'installed as {dst}. In-game pick font slot {a.slot} via "Change font" '
              f'(or registry HKCU\\Software\\Leaf\\ToHeart FontNo={a.slot}).')
    if a.pak:
        d, files = read_pak(a.pak)
        e = next(x for x in files if x[0].upper().startswith('KNJ_ALL'))
        if e[2] != len(data):
            sys.exit('size mismatch with KNJ_ALL.KNJ in PAK')
        bak = a.pak + '.fontbak'
        if not os.path.exists(bak):
            shutil.copy2(a.pak, bak)
            print(f'backup: {bak}')
        enc = bytes((b + KEY[i % 11]) & 0xff for i, b in enumerate(data))
        with open(a.pak, 'r+b') as f:
            f.seek(e[1]); f.write(enc)
        print(f'wrote KNJ_ALL.KNJ inside {a.pak} (used when FontNo=0, "Leaf original")')


def cmd_preview(a):
    Image, _, _ = need_pil()
    data = load_knj(a.knj)
    m = latin_slots(True)
    text = a.text.replace('...', '…')
    W = 26
    lines = [text[i:i + W] for i in range(0, len(text), W)] or ['']
    img = Image.new('L', (W * GW * a.zoom, len(lines) * GH * a.zoom), 40)
    px = img.load()
    for ln, s in enumerate(lines):
        for k, c in enumerate(s):
            idx = m.get(c)
            if idx is None:
                print(f'warning: {c!r} has no glyph slot (TH_Repack would reject it)')
                continue
            if idx == 0:
                continue
            for y, row in enumerate(glyph_to_rows(data, idx - 1)):
                for x, b in enumerate(row):
                    if b:
                        for zy in range(a.zoom):
                            for zx in range(a.zoom):
                                px[(k * GW + x) * a.zoom + zx, (ln * GH + y) * a.zoom + zy] = 255
    img.save(a.out)
    print(f'wrote {a.out}')


HW = 16
NTEXT = NGLYPH + 2


def half_get(data, cell):
    g = data[cell * BPG: cell * BPG + 48]
    return [[(((g[2 * y] << 8) | g[2 * y + 1]) >> (HW - 1 - x)) & 1 for x in range(HW)] for y in range(GH)]


def half_set(data, cell, rows, cw=HW):
    out = bytearray()
    for y in range(GH):
        v = 0
        for x in range(cw):
            v = (v << 1) | (1 if x < len(rows[y]) and rows[y][x] else 0)
        out += v.to_bytes(cw // 8, 'big')
    data[cell * BPG: (cell + 1) * BPG] = out + bytes(BPG - len(out))


def squash_24_to_16(rows24, Image):
    img = Image.new('L', (GW, GH), 0)
    px = img.load()
    for y in range(GH):
        for x in range(GW):
            if rows24[y][x]:
                px[x, y] = 255
    img = img.resize((HW, GH), Image.BOX)
    p2 = img.load()
    return [[p2[x, y] >= 96 for x in range(HW)] for y in range(GH)]


def cmd_half(a):
    Image, ImageDraw, ImageFont = need_pil()
    base = load_knj(a.base)
    CW = a.cell
    out = bytearray(NGLYPH * BPG)
    widths = bytearray([a.jp_width or CW]) * NTEXT
    for cell in range(NGLYPH):
        rows = glyph_to_rows(base, cell)
        if CW == GW:
            half_set(out, cell, rows, CW)
        else:
            half_set(out, cell, squash_24_to_16(rows, Image) if a.jp == 'squash' else [r[:HW] for r in rows])
    S = 8
    font = ImageFont.truetype(a.font, a.size * S, index=a.index)
    m = dict(latin_slots(a.extended))
    m['_'] = NAME_CARET
    y0, h = vertical_origin(font, [c for c in CHARMAP if c != '…'], S)
    print(f'ink height: {h:.1f}px of 24')
    if h > GH:
        print(f'warning: taller than 24px, will clip. Try --size {int(a.size * GH / h)}')
    too_wide = []
    for c, idx in m.items():
        adv = font.getlength(c) / S
        widths[idx] = max(1, min(255, round(adv + a.spacing)))
        if idx == 0:
            continue
        cell = Image.new('L', (CW * S, GH * S), 0)
        dr = ImageDraw.Draw(cell)
        l = font.getbbox(c)[0]
        x = (a.left * S) - min(0, l)
        dr.text((x, y0 + a.dy * S), c, font=font, fill=255,
                stroke_width=a.bold * S if a.bold else 0, stroke_fill=255)
        if (font.getbbox(c)[2] + x) / S > CW + 0.5:
            too_wide.append(c)
        cell = cell.resize((CW, GH), Image.LANCZOS)
        px = cell.load()
        rows = [[px[xx, yy] >= a.threshold for xx in range(CW)] for yy in range(GH)]
        half_set(out, idx - 1, rows, CW)
        ink = [xx for r in rows for xx, on in enumerate(r) if on]
        right = max(ink) + 1 if ink else 0
        widths[idx] = max(1, min(255, max(round(adv + x / S + a.spacing), right + 1)))
    if too_wide:
        print(f'note: {"".join(too_wide)} wider than {CW}px, clipped on the right (lower --size or accept)')
    open(a.out, 'wb').write(out)
    wpath = a.widths or os.path.splitext(a.out)[0] + '_widths.bin'
    open(wpath, 'wb').write(widths)
    print(f'wrote {a.out} (half-width layout) and {wpath} (advance table, {NTEXT} bytes)')
    print('  sample advances: ' + ' '.join(f'{c}={widths[CHARMAP[c]]}' for c in 'iltaemwMW .,'))


def cmd_half_sheet(a):
    Image, _, _ = need_pil()
    cols = a.cols
    if a.mode == 'export':
        data = load_knj(a.knj)
        img = Image.new('L', (cols * HW, ((NGLYPH + cols - 1) // cols) * GH), 0)
        px = img.load()
        for cell in range(NGLYPH):
            ox, oy = (cell % cols) * HW, (cell // cols) * GH
            for y, row in enumerate(half_get(data, cell)):
                for x, b in enumerate(row):
                    if b:
                        px[ox + x, oy + y] = 255
        img.save(a.sheet)
        print(f'wrote {a.sheet}: {cols} cols of 16x24 cells (cell k = text index k+1)')
    else:
        data = load_knj(a.knj)
        img = Image.open(a.sheet).convert('L'); px = img.load()
        if img.width != cols * HW:
            sys.exit(f'sheet width must be {cols}x16')
        for cell in range(NGLYPH):
            ox, oy = (cell % cols) * HW, (cell // cols) * GH
            if oy + GH > img.height:
                break
            half_set(data, cell, [[(px[ox + x, oy + y] >= 128) != a.invert for x in range(HW)] for y in range(GH)])
        open(a.out, 'wb').write(data)
        print(f'wrote {a.out}')


def cmd_overlay(a):
    import json
    Image, _, _ = need_pil()
    meta = json.load(open(os.path.splitext(a.sheet)[0] + '.json', encoding='utf-8'))
    data = load_knj(a.base)
    img = Image.open(a.sheet).convert('L'); px = img.load()
    cols = meta['cols']
    for n, t in enumerate(meta['text']):
        ox, oy = (n % cols) * GW, (n // cols) * GH
        set_glyph(data, t - 1, [[px[ox + x, oy + y] >= 128 for x in range(GW)] for y in range(GH)])
    open(a.out, 'wb').write(data)
    shutil.copyfile(a.widths_in, a.widths)
    print(f'wrote {a.out}: {len(meta["text"])} glyphs from {os.path.basename(a.sheet)}')


def cmd_cells(a):
    import json
    Image, _, _ = need_pil()
    data, base = load_knj(a.knj), load_knj(a.base)
    cells = [c for c in range(NGLYPH) if data[c * BPG:(c + 1) * BPG] != base[c * BPG:(c + 1) * BPG]]
    cols = a.cols
    img = Image.new('L', (cols * GW, ((len(cells) + cols - 1) // cols) * GH), 0); px = img.load()
    for n, c in enumerate(cells):
        ox, oy = (n % cols) * GW, (n // cols) * GH
        for y, row in enumerate(glyph_to_rows(data, c)):
            for x, b in enumerate(row):
                if b:
                    px[ox + x, oy + y] = 255
    img.save(a.sheet)
    json.dump({'cols': cols, 'text': [c + 1 for c in cells]}, open(os.path.splitext(a.sheet)[0] + '.json', 'w'))
    print(f'wrote {a.sheet}: {len(cells)} glyphs')


def cmd_hpreview(a):
    Image, _, _ = need_pil()
    data = load_knj(a.knj)
    widths = open(a.widths, 'rb').read()
    m = latin_slots(True)
    text = a.text.replace('...', '…')
    W = a.maxw
    img = Image.new('L', (W, GH * 4), 40); px = img.load()
    x = 0; line = 0
    for word in text.split(' '):
        ww = sum(widths[m[c]] for c in word if c in m)
        if x + ww > W and x > 0:
            x = 0; line += 1
        for c in word + ' ':
            idx = m.get(c)
            if idx is None:
                continue
            if idx and line < 4:
                for yy, row in enumerate(half_get(data, idx - 1)):
                    for xx, b in enumerate(row):
                        if b and x + xx < W:
                            px[x + xx, line * GH + yy] = 255
            x += widths[idx]
    if a.zoom > 1:
        img = img.resize((img.width * a.zoom, img.height * a.zoom), Image.NEAREST)
    img.save(a.out)
    print(f'wrote {a.out}')


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sp = p.add_subparsers(dest='cmd', required=True)

    h = sp.add_parser('half', help='build a half-width (16px) VWF font + width table for LVNS3_half.exe')
    h.add_argument('font'); h.add_argument('--base', required=True, help='normal 24x24 font for the Japanese glyphs (e.g. LVNS3DAT.PAK)')
    h.add_argument('-o', '--out', required=True); h.add_argument('--widths', help='width table output (default <out>_widths.bin)')
    h.add_argument('--size', type=int, default=20); h.add_argument('--spacing', type=float, default=1, help='extra px after each glyph')
    h.add_argument('--left', type=int, default=0, help='left bearing px'); h.add_argument('--dy', type=float, default=0)
    h.add_argument('--bold', type=int, default=0); h.add_argument('--threshold', type=int, default=110)
    h.add_argument('--jp', choices=['squash', 'crop'], default='squash', help='how to fit 24px Japanese glyphs into 16px')
    h.add_argument('--jp-width', type=int, default=0, help='advance for Japanese/other glyphs (default: the cell width)')
    h.add_argument('--cell', type=int, choices=(16, 24), default=16, help='glyph cell width: 16 = half-width EXE as shipped, 24 = vwfpatch.py --cell 24 (full-size Japanese, larger Latin)')
    h.add_argument('--index', type=int, default=0, help='font number inside a .ttc collection (e.g. 1 = the proportional "P" face of a Japanese font)')
    h.add_argument('--extended', action='store_true'); h.set_defaults(f=cmd_half)

    ov = sp.add_parser('overlay', help='a glyph sheet (cells) over a font -> 24 px cell font + width table')
    ov.add_argument('sheet'); ov.add_argument('--base', required=True); ov.add_argument('-o', '--out', required=True)
    ov.add_argument('--widths-in', required=True); ov.add_argument('--widths', required=True); ov.set_defaults(f=cmd_overlay)
    ce = sp.add_parser('cells', help='the glyphs of a font that differ from --base -> a sheet for overlay')
    ce.add_argument('knj'); ce.add_argument('sheet'); ce.add_argument('--base', required=True)
    ce.add_argument('--cols', type=int, default=16); ce.set_defaults(f=cmd_cells)
    hs = sp.add_parser('half-sheet', help='export/import a half-width font as an editable 16x24 BMP/PNG sheet')
    hs.add_argument('mode', choices=['export', 'import']); hs.add_argument('knj'); hs.add_argument('sheet')
    hs.add_argument('-o', '--out'); hs.add_argument('--cols', type=int, default=64); hs.add_argument('--invert', action='store_true')
    hs.set_defaults(f=cmd_half_sheet)

    hp = sp.add_parser('hpreview', help='preview text with the half-width font + width table')
    hp.add_argument('knj'); hp.add_argument('widths'); hp.add_argument('text'); hp.add_argument('out')
    hp.add_argument('--maxw', type=int, default=600); hp.add_argument('--zoom', type=int, default=2); hp.set_defaults(f=cmd_hpreview)

    e = sp.add_parser('export'); e.add_argument('src'); e.add_argument('out'); e.add_argument('--cols', type=int, default=64)
    e.set_defaults(f=cmd_export)

    i = sp.add_parser('import'); i.add_argument('sheet'); i.add_argument('--base', required=True); i.add_argument('-o', '--out', required=True)
    i.add_argument('--cols', type=int, default=64); i.add_argument('--threshold', type=int, default=128)
    i.add_argument('--invert', action='store_true', help='sheet is black ink on white')
    i.set_defaults(f=cmd_import)

    l = sp.add_parser('latin'); l.add_argument('src'); l.add_argument('out'); l.add_argument('--zoom', type=int, default=3)
    l.add_argument('--extended', action='store_true'); l.set_defaults(f=cmd_latin)

    t = sp.add_parser('ttf'); t.add_argument('font'); t.add_argument('--base', required=True); t.add_argument('-o', '--out', required=True)
    t.add_argument('--size', type=int, default=22, help='font size in px (default 22)')
    t.add_argument('--align', choices=['center', 'left'], default='center')
    t.add_argument('--left', type=int, default=1, help='left margin px when --align left')
    t.add_argument('--dx', type=float, default=0); t.add_argument('--dy', type=float, default=0, help='nudge glyphs (px, +down)')
    t.add_argument('--bold', type=int, default=0, help='stroke width px')
    t.add_argument('--threshold', type=int, default=110, help='0-255 ink cutoff after downsampling (lower = bolder)')
    t.add_argument('--no-aa', dest='antialias_threshold', action='store_false', help='render directly at 24px without supersampling')
    t.add_argument('--chars', help='only (re)render these characters')
    t.add_argument('--extended', action='store_true', help='also replace / accents and heart (overwrites hiragana slots!)')
    t.set_defaults(f=cmd_ttf)

    s = sp.add_parser('install'); s.add_argument('knj'); s.add_argument('--slot', type=int, choices=range(1, 8)); s.add_argument('--game', default='.')
    s.add_argument('--pak'); s.set_defaults(f=cmd_install)

    v = sp.add_parser('preview'); v.add_argument('knj'); v.add_argument('text'); v.add_argument('out'); v.add_argument('--zoom', type=int, default=1)
    v.set_defaults(f=cmd_preview)

    a = p.parse_args()
    if a.cmd == 'install' and not (a.slot or a.pak):
        p.error('install needs --slot N (with --game DIR) or --pak FILE')
    a.f(a)


if __name__ == '__main__':
    main()
