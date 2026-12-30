"""debugjump.py - debug copy of the English EXE with a "Jump to Scene" menu item.

  python debugjump.py [IN_EXE] [OUT_EXE]     # default ../build/LVNS3.exe -> ../LVNS3/LVNS3_DEBUG.EXE

Not part of the release. It reads LVNS3DBG.PAK (build.py: every choice shows the scene it leads
to, e.g. "A. ... (0744)") instead of LVNS3SCN.PAK. The window title shows the current scene ("...  [Scene 0303]"). The menu bar gets "&Jump to Scene..." (command 0x9c73). During a game
it opens a dialog asking for a scene number in hex (prefilled with the current one; the arrows
step to the next/previous scene that exists); the scene
is checked against the scenes in LVNS3SCN.PAK, then started at block *01 the same way
loading a save does:
  * WM_COMMAND (0x415399): stores the scene and sets the game's restart flag [0x441462] = 2,
    which makes the scenario interpreter return to the main loop (as after a load).
  * main loop (0x412373), before the interpreter is restarted: fade out (0x406f20), the load
    path's resets (0x421ab0, 0x419260, 0x4196e0, 0x419830), then LoadScene(scene, 1) (0x410bf0),
    then the block pointer is set to block *01 (*00 is End20 in every
    scene, which returns to the title), as the game's new-game and load paths do. Flags, date and the rest of the state are kept.
The game's own DEBUG_MENU resource (a flag viewer) has no handler left in this build.
"""
import os, struct, sys
HERE = os.path.dirname(os.path.abspath(__file__))
import paths
ROOT = paths.ROOT
sys.path.insert(0, HERE)
import pefile
import rsrcpatch
from exemenu import add_section, next_rva, parse_pe, IMAGE_BASE
from leafpak import read_pak, extract, split_scene


DEBUG_PAK = 'LVNS3DBG.PAK'
SCN_NAME = b'LVNS3SCN.PAK\0'


def choice_targets(pak):
    import scncheck as sc, scndump as sd
    M = sc.MNEMONIC
    stop = {M['End20'], M['EndFF'], M['Return2D'], M['Nazo6B']}
    d, files = read_pak(pak)
    out = {}
    for f in files:
        sid = int(f[0][:4], 16)
        s, _ = split_scene(extract(d, f))
        _, items = sd.ops_with_pos(bytes(s), True)
        for pos, kind, v in items:
            if kind != 'op' or v[0] != M['Choice']:
                continue
            a = v[1]
            end = pos + 1 + len(a)
            for i in range(a[1]):
                blk, start = a[2 + 2 * i], end + a[3 + 2 * i]
                for p2, k2, v2 in items:
                    if p2 < start or k2 != 'op':
                        continue
                    if v2[0] == M['Jump']:
                        tgt = (v2[1][0] << 8) | v2[1][1]
                        if tgt != sid:
                            out[(sid, blk)] = tgt
                        break
                    if v2[0] in stop and p2 > start:
                        break
    return out


def annotate_choices(merged, out_path, pak):
    import re
    tg = choice_targets(pak)
    lines = open(merged, encoding='utf-8-sig').read().split('\n')
    sid, text_half, blk, n = None, False, None, 0
    for i, l in enumerate(lines):
        c = l.rstrip('\r')
        if c.startswith('ScenarioStart '):
            sid, text_half, blk = int(c.split()[1], 16), False, None
        elif c.startswith('ScenarioEnd'):
            text_half = True
        elif text_half and re.match(r'^\*[0-9a-fA-F]+$', c):
            blk = int(c[1:], 16)
        elif text_half and c.startswith('` ') and (sid, blk) in tg:
            j = i + 1
            while j < len(lines) and not lines[j].startswith(('` ', 'EndTextBlk', '*')):
                j += 1
            if j < len(lines) and lines[j].startswith('` '):
                continue
            m = re.match(r'^(.*?)([@\\|]*)$', c)
            lines[i] = f'{m.group(1)} ({tg[(sid, blk)]:04X}){m.group(2)}' + ('\r' if l.endswith('\r') else '')
            n += 1
            tg.pop((sid, blk))
    open(out_path, 'w', encoding='utf-8', newline='').write('\n'.join(lines))
    return n


def preludes(pak):
    import scncheck as sc, scndump as sd
    M = sc.MNEMONIC
    BG = {M[n] for n in ('LoadBG', 'LoadBG2', 'LoadVisualScene', 'LoadHVisualScene', 'LoadVisual',
                         'LoadCharacterAndBg')}
    SHOW = {M['LoadBG'], M['LoadVisual']}
    CHR = {M[n] for n in ('ChangeCharacter', 'LoadCharacter', 'ClearAndLoadCharacter',
                          'LoadThreeCharacters', 'ClearCharacter')}
    BGM_ON, BGM_OFF = M['StartBGM'], {M['PauseBGM'], M['FadeBGM']}
    DISP, EOT, JUMP, CHG, EFFECT = M['DisplayMessage'], M['EndTextBlk'], M['Jump'], M['ChangeCharacter'], M['Effect']
    STOP = bytes([M['PauseBGM'], M['StopPCM']])
    d, files = read_pak(pak)
    SC = {}
    for f in files:
        s, t = split_scene(extract(d, f))
        SC[int(f[0][:4], 16)] = (sd.ops_with_pos(bytes(s), True), sd.ops_with_pos(bytes(t), False))
    preds = {}
    for sid, ((offs, items), _) in sorted(SC.items()):
        for pos, kind, v in items:
            if kind == 'op' and v[0] == JUMP:
                preds.setdefault((v[1][0] << 8) | v[1][1], []).append((sid, pos))

    def text_ops(sid, k):
        offs, items = SC[sid][1]
        out = []
        if k < len(offs):
            for pos, kind, v in items:
                if pos >= offs[k] and kind == 'op':
                    if v[0] == EOT:
                        break
                    out.append(v)
        return out

    targets = {}
    for t, l in preds.items():
        for p, _ in l:
            targets.setdefault(p, set()).add(t)
    hub = {p for p, t in targets.items() if len(t) > 5}

    def walk(sid, upto, segment=False):
        offs, items = SC[sid][0]
        out = []
        for pos, kind, v in items:
            if kind != 'op' or pos < (offs[1] if len(offs) > 1 else 0):
                continue
            if pos >= upto:
                break
            if segment and v[0] == JUMP:
                out = []
                continue
            out += text_ops(sid, v[1][0]) if v[0] == DISP else [v]
        return out

    memo = {}
    def entry(sid, seen=()):
        if sid not in memo:
            if sid in seen or len(seen) > 8 or sid not in preds:
                return []
            p, pos = preds[sid][0]
            if p in hub:
                memo[sid] = walk(p, pos, segment=True)
            else:
                memo[sid] = entry(p, seen + (sid,)) + walk(p, pos)
        return memo[sid]

    out = {}
    for sid in SC:
        ops = entry(sid)
        music = None
        for v in ops:
            music = v if v[0] == BGM_ON else (None if v[0] in BGM_OFF else music)
        last = max([i for i, v in enumerate(ops) if v[0] in BG], default=None)
        seq, slots = [], {}
        for v in (ops[last:] if last is not None else []):
            if v[0] == CHG:
                slots[v[1][0]] = v
            elif v[0] in BG | CHR:
                seq.append(v)
                if v[0] in SHOW:
                    seq.append((EFFECT, b'\x0a'))
        seq += [v for v in slots.values() if v[1][1:] != b'\xff\xff']
        if music:
            seq.insert(0, music)
        out[sid] = STOP + b''.join(bytes([b]) + bytes(a) for b, a in seq) + bytes([EOT])
    return out

CMD_ID = 0x9c73
EDIT_ID, SPIN_ID = 100, 101
HOOK_CMD, HOOK_CMD_BACK, WNDPROC_DONE = 0x415399, 0x4153a2, 0x41615e
HOOK_LOOP, HOOK_LOOP_BACK = 0x412373, 0x41237a
HOOK_CMD_ORIG = bytes.fromhex('8d86c063ffff83f832')
HOOK_LOOP_ORIG = bytes.fromhex('668935800c4400')
HOOK_TITLE, HOOK_TITLE_BACK = 0x410d64, 0x410d6b
HOOK_TITLE_ORIG = bytes.fromhex('66892d209b4300')
HOOK_REDRAW, HOOK_REDRAW_BACK = 0x41f040, 0x41f046
HOOK_REDRAW_ORIG = bytes.fromhex('51a17c0c4400')

def menu_with_jump(b):
    out = bytearray(b[:4]); p = 4
    while p < len(b):
        flags = struct.unpack_from('<H', b, p)[0]
        q = p + 2 + (0 if flags & 0x10 else 2)
        _, q = rsrcpatch._sz(b, q)
        out += b[p:q]
        if not flags & 0x10 and struct.unpack_from('<H', b, p + 2)[0] == 0x9c5e:
            out += struct.pack('<HH', 0, CMD_ID) + '&Jump to Scene...'.encode('utf-16le') + b'\0\0'
        p = q
    return bytes(out)


def jump_dialog():
    def item(style, x, y, cx, cy, iid, cls, text):
        t = struct.pack('<IIhhhhH', style | 0x50000000, 0, x, y, cx, cy, iid)
        c = (b'\xff\xff' + struct.pack('<H', cls)) if isinstance(cls, int) else cls.encode('utf-16le') + b'\0\0'
        return t + c + text.encode('utf-16le') + b'\0\0' + b'\0\0'
    items = [item(0, 7, 9, 70, 8, 0xffff, 0x82, 'Scene number (hex):'),
             item(0x00810088, 80, 7, 36, 12, EDIT_ID, 0x81, ''),
             item(0, 117, 7, 11, 12, SPIN_ID, 'msctls_updown32', ''),
             item(0x00010001, 7, 26, 54, 14, 1, 0x80, 'Jump'),
             item(0x00010000, 74, 26, 54, 14, 2, 0x80, 'Cancel')]
    style = 0x80C800C0 | 0x0800
    out = bytearray(struct.pack('<IIHhhhh', style, 0, len(items), 0, 0, 135, 47))
    out += b'\0\0' + b'\0\0' + 'Jump to Scene'.encode('utf-16le') + b'\0\0'
    out += struct.pack('<H', 8) + 'MS Shell Dlg'.encode('utf-16le') + b'\0\0'
    for it in items:
        out += b'\0' * (-len(out) % 4) + it
    return bytes(out)


def iat(pe, name):
    for e in pe.DIRECTORY_ENTRY_IMPORT:
        for i in e.imports:
            if i.name and i.name.decode() == name:
                return i.address
    sys.exit(f'{name} is not imported')


IMPORTS = {'DialogBoxParamA': 0x4271F8, 'SendDlgItemMessageA': 0x427210, 'SetDlgItemTextA': 0x427218,
           'EndDialog': 0x4271A4, 'MessageBoxA': 0x4271AC, 'wsprintfA': 0x4271A0, 'SendMessageA': 0x427194}


def code(sec, pe, scenes, pre):
    import cpatch
    for name, slot in IMPORTS.items():
        if iat(pe, name) != slot:
            sys.exit(f'{name}: import slot {iat(pe, name):#x}, patches/game.h has {slot:#x}')
    data = bytearray(0x2000)
    for s in scenes:
        data[s >> 3] |= 1 << (s & 7)
    table = len(data)
    data += bytes(4 * (max(scenes) + 1))
    for sid, blob in sorted(pre.items()):
        struct.pack_into('<I', data, table + 4 * sid, sec + len(data))
        data += blob
    CODE = sec + (len(data) + 0xff & ~0xff)
    enc, labels = cpatch.build(['debugjump.c', 'debugjump.S'], CODE,
                               defsyms={'scene_bitmap': sec, 'prelude': sec + table})
    return bytes(data) + b'\0' * (CODE - sec - len(data)) + enc, labels


def main():
    src = sys.argv[1] if len(sys.argv) > 1 else os.path.join(paths.BUILD, 'LVNS3.exe')
    out = sys.argv[2] if len(sys.argv) > 2 else os.path.join(paths.GAME, 'LVNS3_DEBUG.EXE')
    scn = os.path.join(os.path.dirname(src), 'LVNS3SCN.PAK')
    d = bytearray(open(src, 'rb').read())
    pe = pefile.PE(data=bytes(d))
    scenes = [int(f[0][:4], 16) for f in read_pak(scn)[1]]
    tree = rsrcpatch._read_tree(pe)
    for tk, names in tree:
        for i, (nk, langs) in enumerate(names):
            if tk == rsrcpatch.RT_MENU and nk == 'MAX_MENU':
                names[i] = (nk, [(l, menu_with_jump(b), cp) for l, b, cp in langs])
        if tk == rsrcpatch.RT_DIALOG:
            names.append(('JUMP_DIALOG', [(1041, jump_dialog(), 0)]))
            names.sort(key=lambda n: str(n[0]))
    rs_rva = next_rva(d)
    rs = rsrcpatch._serialize(tree, rs_rva)
    if add_section(d, b'.rsrcdb\0', rs) != IMAGE_BASE + rs_rva:
        sys.exit('resource section placed at an unexpected RVA')
    opt = parse_pe(d)[2]
    struct.pack_into('<II', d, opt + 96 + 2 * 8, rs_rva, len(rs))
    sec = IMAGE_BASE + next_rva(d)
    pre = preludes(paths.ORIG_SCN)
    blob, labels = code(sec, pe, scenes, pre)
    if add_section(d, b'.dbgjmp\0', blob, 0xE0000060) != sec:
        sys.exit('code section placed at an unexpected RVA')
    secs = parse_pe(d)[4]
    def off(va):
        for s in secs:
            if s[1] <= va - IMAGE_BASE < s[1] + s[2]:
                return va - IMAGE_BASE - s[1] + s[3]
        raise ValueError(hex(va))
    for at, orig, to in ((HOOK_CMD, HOOK_CMD_ORIG, labels['cmdhook']), (HOOK_LOOP, HOOK_LOOP_ORIG, labels['mainloop']),
                          (HOOK_TITLE, HOOK_TITLE_ORIG, labels['titlehook']),
                          (HOOK_REDRAW, HOOK_REDRAW_ORIG, labels['redrawhook'])):
        o = off(at)
        if bytes(d[o:o + len(orig)]) != orig:
            sys.exit(f'unexpected bytes at {at:#x}')
        d[o:o + len(orig)] = b'\xe9' + struct.pack('<i', to - (at + 5)) + b'\x90' * (len(orig) - 5)
    k = 0
    i = d.find(SCN_NAME)
    while i != -1:
        d[i:i + len(SCN_NAME)] = DEBUG_PAK.encode() + b'\0'; k += 1
        i = d.find(SCN_NAME, i + 1)
    if not k:
        sys.exit('LVNS3SCN.PAK name not found')
    struct.pack_into('<I', d, opt + 64, 0)
    open(out, 'wb').write(d)
    print(f'{sum(len(b) > 3 for b in pre.values())} scenes get the screen/music of the scene that leads into them')
    print(f'{out}: "Jump to Scene..." (menu id {CMD_ID:#x}), {len(scenes)} scenes known, '
          f'hooks at {HOOK_CMD:#x} and {HOOK_LOOP:#x}')


if __name__ == '__main__':
    main()
