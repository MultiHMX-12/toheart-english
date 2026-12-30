"""vwfpatch.py - add variable-width text to the half-width To Heart EXE (originals/LVNS3_half.exe).

The half-width EXE (patch.s applied to the 2003 LVNS3 build) draws every glyph 16 px wide and
advances a fixed 11 px (`+0x0B` at three sites). This tool adds a `.vwf` section holding a
per-glyph advance table (1 byte per text glyph index, 2771 entries) and hooks those three sites:

  site  draw-skip check (stash index)      advance (+11 -> +width[idx])
  1     0x41EC9B test di,di / je 41ECD1   0x41ECD1 mov ax,[439C14]; add ax,0Bh      (dialogue)
  2     0x41F2C7 test ax,ax / je 41F2FC   0x41F2FC add di,0Bh; cmp di,268h           (redraw)
  3     0x41F64E test ax,ax / je 41F674   0x41F674 add edi,0Bh; cmp di,268h          (redraw/log)

Usage:
  python vwfpatch.py patch  IN.exe OUT.exe [--widths widths.bin]   # add section + hooks
  python vwfpatch.py widths EXE widths.bin                          # just replace the table
Without --widths, every glyph gets 11 px, so behaviour is identical to the unpatched EXE.
A glyph value with bit 15 set is a "letter pair" (0x8000 | a<<7 | b, used by exemenu.py for player
names longer than 6 letters); its width is width[a] + width[b].
knjfont.py `half` writes widths.bin next to the KNJ it builds.
"""
import argparse, os, struct, sys, shutil
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

IMAGE_BASE = 0x400000
SEC_RVA = 0x4A000
SEC_VA = IMAGE_BASE + SEC_RVA
SEC_SIZE = 0x1000
CODE_VA = SEC_VA + 0x010
TABLE_OFF = 0x400
TABLE_VA = SEC_VA + TABLE_OFF
NGLYPH_TABLE = 2771
DEFAULT_W = 11
SECTION_NAME = b'.vwf\0\0\0\0'

HOOKS = {
    'save1': (0x1EC9B, bytes.fromhex('6685ff7431')),
    'adv1':  (0x1ECD1, bytes.fromhex('66a1149c43006683c00b')),
    'save2': (0x1F2C7, bytes.fromhex('6685c07430')),
    'adv2':  (0x1F2FC, bytes.fromhex('6683c70b6681ff6802')),
    'save3': (0x1F64E, bytes.fromhex('6685c07421')),
    'adv3':  (0x1F674, bytes.fromhex('83c70b6681ff6802')),
}


def assemble():
    import cpatch
    return cpatch.build(['vwf.c', 'vwf.S'], CODE_VA, defsyms={'width_table': TABLE_VA})


def call_bytes(at_rva, target_va, total_len):
    rel = target_va - (IMAGE_BASE + at_rva + 5)
    return b'\xe8' + struct.pack('<i', rel) + b'\x90' * (total_len - 5)


def parse_pe(d):
    pe = struct.unpack_from('<I', d, 0x3C)[0]
    nsec = struct.unpack_from('<H', d, pe + 6)[0]
    opt = pe + 24
    sec_tab = opt + struct.unpack_from('<H', d, pe + 20)[0]
    return pe, nsec, opt, sec_tab


def find_section(d):
    pe, nsec, opt, sec_tab = parse_pe(d)
    for i in range(nsec):
        o = sec_tab + 40 * i
        if d[o:o + 8] == SECTION_NAME:
            return struct.unpack_from('<I', d, o + 20)[0]
    return None


def write_widths(d, widths):
    raw = find_section(d)
    if raw is None:
        sys.exit('EXE has no .vwf section - run `patch` first')
    if len(widths) != NGLYPH_TABLE:
        sys.exit(f'widths table must be {NGLYPH_TABLE} bytes')
    d[raw + TABLE_OFF: raw + TABLE_OFF + NGLYPH_TABLE] = widths


CELL24 = {0x413920: 'b902000000', 0x4139BB: 'b902000000', 0x413A23: 'b902000000',
          0x413991: '81c770fdffff', 0x4139FC: '81c770fdffff', 0x413A64: '81c770fdffff'}


def cmd_patch(a):
    d = bytearray(open(a.input, 'rb').read())
    if find_section(d) is not None:
        sys.exit('already patched (has .vwf); use `widths` to update the table')
    for name, (off, orig) in HOOKS.items():
        if d[off:off + len(orig)] != orig:
            sys.exit(f'{name}: unexpected bytes at {off:#x} ({d[off:off+len(orig)].hex()}); is this originals/LVNS3_half.exe?')
    pe, nsec, opt, sec_tab = parse_pe(d)
    new_hdr = sec_tab + 40 * nsec
    first_raw = min(struct.unpack_from('<I', d, sec_tab + 40 * i + 20)[0] for i in range(nsec))
    if new_hdr + 40 > first_raw or any(d[new_hdr:new_hdr + 40]):
        sys.exit('no room for another section header')
    size_of_image = struct.unpack_from('<I', d, opt + 56)[0]
    if size_of_image != SEC_RVA:
        sys.exit(f'unexpected SizeOfImage {size_of_image:#x}')
    file_align = struct.unpack_from('<I', d, opt + 36)[0]
    raw_ptr = (len(d) + file_align - 1) // file_align * file_align
    d += b'\0' * (raw_ptr - len(d))

    code, labels = assemble()
    if 0x10 + len(code) > TABLE_OFF:
        sys.exit('code too large')
    sec = bytearray(SEC_SIZE)
    sec[0x10:0x10 + len(code)] = code
    sec[TABLE_OFF:TABLE_OFF + NGLYPH_TABLE] = bytes([DEFAULT_W]) * NGLYPH_TABLE
    d += sec

    hdr = SECTION_NAME + struct.pack('<IIIIIIHHI', SEC_SIZE, SEC_RVA, SEC_SIZE, raw_ptr, 0, 0, 0, 0, 0xE0000060)
    d[new_hdr:new_hdr + 40] = hdr
    struct.pack_into('<H', d, pe + 6, nsec + 1)
    struct.pack_into('<I', d, opt + 56, SEC_RVA + SEC_SIZE)

    for name, (off, orig) in HOOKS.items():
        d[off:off + len(orig)] = call_bytes(off, labels[name], len(orig))

    if a.cell == 24:
        import cpatch
        cpatch.apply_sites(d, 'vwf_cell24.S', {va: bytes.fromhex(h) for va, h in CELL24.items()},
                           lambda va: va - IMAGE_BASE, '--cell 24')
    if a.widths:
        write_widths(d, open(a.widths, 'rb').read())
    open(a.output, 'wb').write(d)
    print(f'wrote {a.output}: .vwf section at VA {SEC_VA:#x}, code {len(code)} bytes, '
          f'table at file {raw_ptr + TABLE_OFF:#x} ({"from " + a.widths if a.widths else "all 11px"})')
    for k in HOOKS:
        print(f'  {k:11} {labels[k]:#x}')


def cmd_widths(a):
    d = bytearray(open(a.exe, 'rb').read())
    write_widths(d, open(a.widths, 'rb').read())
    shutil.copy2(a.exe, a.exe + '.prevwidths')
    open(a.exe, 'wb').write(d)
    print(f'updated width table in {a.exe} (previous copy: {a.exe}.prevwidths)')


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sp = p.add_subparsers(dest='cmd', required=True)
    x = sp.add_parser('patch'); x.add_argument('input'); x.add_argument('output'); x.add_argument('--widths')
    x.add_argument('--cell', type=int, choices=(16, 24), default=16, help='glyph cell width (24 = full-size cells, see CELL24)')
    x.set_defaults(f=cmd_patch)
    w = sp.add_parser('widths'); w.add_argument('exe'); w.add_argument('widths'); w.set_defaults(f=cmd_widths)
    a = p.parse_args(); a.f(a)


if __name__ == '__main__':
    main()
