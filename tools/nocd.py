"""nocd.py - make the English exe run without the CD, play the soundtrack through _inmm.dll and
never make its own (broken) font slots.

  python nocd.py EXE            patch EXE in place (build.py does this to build/LVNS3.exe)
  python nocd.py EXE --keep-cd  only fixes 3-6: the game still needs its CD and plays CD audio

1. Disc check: at start-up the game scans drives A-Z for a CD-ROM holding its file and shows
   "Please insert the "To Heart" CD." in a retry loop until it finds one (function at 0x420200).
   The loop start (0x420230: xor edi,edi / lea esi,[edi+41h]) becomes a jump to the function's
   normal return (0x4202E2), so no drive is scanned and no box appears.
2. Music: the BGM is CD audio, played through winmm's mciSendCommand. _inmm.dll (in the game
   folder, with _inmm.ini listing the CD\\*.flac tracks) is a winmm stand-in that plays files
   instead; it exports every winmm function with its first letter replaced by "_". So the import
   WINMM.dll becomes _INMM.dll and each imported name gets the same "_" (as in the fan-patched
   Japanese exe).
3. First-run font maker: at start-up (0x418420) the game reads HKCU\\Software\\Leaf\\ToHeart
   MkKnj1st and, when it is not set (a fresh PC), opens MKKNJ_DIALOG, which renders
   LVNS3_01..07.KNJ from Windows fonts - the wrong layout for this build - and sets the value.
   The test at 0x418496 (jne 0x41857B) becomes an unconditional jmp to the function's exit, the
   path the game already takes once MkKnj1st is set; the dialog never opens.
4. "Change Font" removed from the title menu and the in-game (right-click) menu: every slot holds
   the same font (font 0 in LVNS3DAT.PAK, LVNS3_0N.KNJ), so the option is useless. Both menus are
   drawn by the menu routine 0x417240 from a table of item pointers + a count, and the chosen
   index then goes to a jump table. The item is taken out of the pointer table (the items after
   it move up one), the count drops by one, and title_item / ingame_item (patches/nocd.c)
   map the shown position back to the original index
   (position >= the removed one -> +1), so all of the game's own handling stays as it was:
     title    table 0x42C794, push 6 -> 5 (0x4130F0), remap after the call (0x4131EA), item 3
     in-game  table 0x42C91C, count 8/10 -> 7/9 (lea at 0x416C44), remap after the cursor index
              is saved (0x416DBB), item 5; its only dynamic enable flag ("Back to Last Choice",
              flags[8] at 0x42D5FC, set at 0x416C26) moves to flags[7]
Each patch checks the bytes it replaces first, and does nothing if the exe already has it.
"""
import os, struct, sys

DISC_SITES = {0x420230: bytes.fromhex('33ff8d7741')}
SITES = {
    0x418496: bytes.fromhex('0f85df000000'),
    0x414E5B: bytes.fromhex('7f15'),
    0x414E70: bytes.fromhex('7e0c'),
    0x415246: bytes.fromhex('7f12'),
    0x415255: bytes.fromhex('7f03'),
    0x41561D: bytes.fromhex('0f8f9b020000'),
    0x41562E: bytes.fromhex('0f8f8a020000'),
    0x413ABD: bytes.fromhex('85f67428'),
    0x412E4B: bytes.fromhex('b803000000'),
    0x4130F0: bytes.fromhex('6a06'),
    0x416C44: bytes.fromhex('8d4c0908'),
    0x416C26: bytes.fromhex('a2fcd54200'),
}
PAGE_VA = 0x41DF5B
PAGE_OLD = bytes.fromhex('e9210e0000')
LOGSCENE_VA = 0x42101B
LOGSCENE_OLD = bytes.fromhex('668b86229e430050e8a8030000')
LOGTEXT_VA = 0x421034
LOGTEXT_OLD = bytes.fromhex('33d233c9668b96249e430068e400000068e5000000668b4c500203c851')
DATADIR_VA = 0x41FA75
DATADIR_OLD = bytes.fromhex('8b15c8c44200')
HOOKS = [(PAGE_VA, PAGE_OLD, 'waitpage'), (LOGSCENE_VA, LOGSCENE_OLD, 'log_scene'),
         (LOGTEXT_VA, LOGTEXT_OLD, 'log_text'),
         (0x4131EA, bytes.fromhex('83c4048bd8'), 'title_menu'),
         (0x416DBB, bytes.fromhex('0fbfc083f809'), 'ingame_menu'),
         (DATADIR_VA, DATADIR_OLD, 'datadir')]


def sections(b):
    pe = struct.unpack_from('<I', b, 0x3C)[0]
    nsec = struct.unpack_from('<H', b, pe + 6)[0]
    opt = struct.unpack_from('<H', b, pe + 20)[0]
    base = struct.unpack_from('<I', b, pe + 24 + 28)[0]
    imp_rva = struct.unpack_from('<I', b, pe + 24 + 96 + 8)[0]
    secs = []
    for i in range(nsec):
        o = pe + 24 + opt + 40 * i
        vsize, va, rsize, raw = struct.unpack_from('<IIII', b, o + 8)
        secs.append((va, max(vsize, rsize), raw))
    return base, imp_rva, secs


def section_names(b):
    pe = struct.unpack_from('<I', b, 0x3C)[0]
    nsec = struct.unpack_from('<H', b, pe + 6)[0]
    opt = struct.unpack_from('<H', b, pe + 20)[0]
    return [(bytes(b[pe + 24 + opt + 40 * i:pe + 24 + opt + 40 * i + 8]),) for i in range(nsec)]


def rva2off(secs, rva):
    for va, size, raw in secs:
        if va <= rva < va + size:
            return raw + rva - va
    raise ValueError(f'rva {rva:#x} is in no section')


def cstr(b, o):
    return bytes(b[o:b.index(0, o)])


def jmp(frm, to, size=5):
    return b'\xe9' + struct.pack('<i', to - (frm + 5)) + b'\x90' * (size - 5)


def remove_change_font(b, base, secs, path):
    def off(va):
        return rva2off(secs, va - base)

    def get(va, n):
        return bytes(b[off(va):off(va) + n])

    def put(va, data):
        b[off(va):off(va) + len(data)] = data

    t = [struct.unpack('<I', get(0x42C794 + 4 * k, 4))[0] for k in range(6)]
    put(0x42C794 + 12, struct.pack('<3I', t[4], t[5], t[5]))
    g = [struct.unpack('<I', get(0x42C91C + 4 * k, 4))[0] for k in range(10)]
    put(0x42C91C + 20, struct.pack('<5I', g[6], g[7], g[8], g[9], g[9]))
    return 'Change Font removed from both menus'


def patch(path, keep_cd=False):
    b = bytearray(open(path, 'rb').read())
    base, imp_rva, secs = sections(b)
    notes = []
    import cpatch
    off = lambda va: rva2off(secs, va - base)
    o = off(0x420230)
    if keep_cd:
        if b[o:o + 5] != DISC_SITES[0x420230]:
            sys.exit(f'{path}: disc check already removed, --keep-cd needs an EXE without it')
        notes.append('disc check kept')
    else:
        n = cpatch.apply_sites(b, 'nocd_disc.S', DISC_SITES, off, path)
        notes.append('disc check removed' + ('' if n else ' (already)'))
    n = cpatch.apply_sites(b, 'nocd_sites.S', SITES, off, path)
    notes.append('first-run font maker disabled, window sizes always available, font forced to the PAK one, '
                 'default window 1024x768' + ('' if n else ' (already)'))
    if any(name == b'.logpg\0\0' for name, *_ in section_names(b)):
        notes.append('menus, pages and data folder already patched')
    else:
        for va, old, _ in HOOKS:
            o = rva2off(secs, va - base)
            if b[o:o + len(old)] != old:
                sys.exit(f'{path}: unexpected bytes at {va:#x} ({b[o:o + len(old)].hex()}), not patched')
        notes.append(remove_change_font(b, base, secs, path))
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        import exemenu, cpatch, re
        va0 = base + exemenu.next_rva(b)
        lens = bytearray(256)
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        import paths
        oph = paths.OPCODES_H
        for m in re.finditer(r'\{0x([0-9a-fA-F]{2}), std::make_tuple\("\w+", (-?\d+)\)\}', open(oph).read()):
            if int(m.group(2)) >= 0:
                lens[int(m.group(1), 16)] = 1 + int(m.group(2))
        lens[0x25], lens[0x3F], lens[0xBE] = 1, 2, 4
        code, labels = cpatch.build(['nocd.c', 'nocd.S'], va0 + len(lens), defsyms={'op_len': va0})
        if exemenu.add_section(b, b'.logpg\0\0', bytes(lens) + code, 0x60000020) != va0:
            sys.exit(f'{path}: .logpg placed at an unexpected address')
        base, imp_rva, secs = sections(b)
        for va, old, name in HOOKS:
            o = rva2off(secs, va - base)
            b[o:o + len(old)] = jmp(va, labels[name], len(old))
        notes += ['pages cleared and logged', 'data folder is the EXE folder']
    if keep_cd:
        open(path, 'wb').write(b)
        return notes + ['CD audio kept (WINMM.dll)']
    d = rva2off(secs, imp_rva)
    done = False
    while True:
        oft, _, _, name_rva, ft = struct.unpack_from('<IIIII', b, d)
        if not name_rva:
            break
        no = rva2off(secs, name_rva)
        dll = cstr(b, no)
        if dll.upper() in (b'WINMM.DLL', b'_INMM.DLL'):
            if dll.upper() == b'_INMM.DLL':
                notes.append('already loads _INMM.dll'); done = True; break
            b[no:no + len(dll)] = b'_INMM.dll'
            t = rva2off(secs, oft or ft)
            n = 0
            while True:
                entry = struct.unpack_from('<I', b, t)[0]
                if not entry:
                    break
                if not entry & 0x80000000:
                    b[rva2off(secs, entry) + 2] = ord('_'); n += 1
                t += 4
            notes.append(f'WINMM.dll -> _INMM.dll ({n} functions)'); done = True
            break
        d += 20
    if not done:
        sys.exit(f'{path}: no WINMM.dll import found, not patched')
    open(path, 'wb').write(b)
    return notes


if __name__ == '__main__':
    args = [x for x in sys.argv[1:] if x != '--keep-cd']
    if len(args) != 1:
        sys.exit(__doc__)
    print('nocd: ' + ', '.join(patch(args[0], keep_cd='--keep-cd' in sys.argv)))
