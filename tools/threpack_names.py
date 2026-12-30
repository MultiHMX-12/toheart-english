"""threpack_names.py - build build/threpack/th_repack: TH_Repack + the player-name opcodes.

TH_Repack's text compiler (tools/threpack/main_modded.c, from TH-Repack-Tools) has no names for opcodes 0xD1-0xF2
(SayName: print one character of a player-name field), so a script line "SayNameD8" is
rejected. Neither does it know two text opcodes the original scenes use: "WaitClick" (0x25,
wait for a click without the cursor) and "FillScreen XX" (0x3F XX, fill the screen with palette
colour XX, clearing the sprites); both are added the same way. This copies main_modded.c, adds one rule in front of both opcode-table lookups
("SayNameXX" -> byte XX) and compiles it with GCC (32-bit, as on Windows) to build/threpack/th_repack.
It also points the heart (script '♥') at text code 0x100, the original font's heart (the
Japanese script's ＠), instead of 0x5B, a hiragana slot (ふ) only a --extended font redraws.
Japanese text: any 3-byte UTF-8 character outside TH_Repack's own table (kana, kanji,
full-width forms, box drawing) is looked up in the game's font table (tools/headers/
fonttable.h, from toheart-tools; index = text code) and written as that code (2 bytes, high byte first), so script
lines can hold the original kanji. The search of the 3-byte table is also bounded (it ran off
the table for an unknown character).
main_modded.c itself is not modified. Where Windows' C library and glibc differ (strtol(NULL),
overlapping memcpy, CR LF) the copy behaves as it did on Windows.

  python threpack_names.py
"""
import glob, os, subprocess, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import paths
SRC = paths.REPACK_C
OUT_C = os.path.join(paths.BUILD, 'threpack', 'main_names.c')
OUT_EXE = os.path.join(paths.BUILD, 'threpack', 'th_repack')

ANCHOR = '\t\tTokens[strcspn(Tokens, "\\n")] = 0;\t\t//Remove newline\n\n\t\tOPCODES:\n'
RULE = ('\t\tTokens[strcspn(Tokens, "\\n")] = 0;\t\t//Remove newline\n\n'
        '\t\tif (strncmp(Tokens, "SayName", 7) == 0)\t//player-name opcodes 0xD1-0xF2 (added)\n'
        '\t\t{\n'
        '\t\t\tText[TextPosition++] = (char)strtol(Tokens + 7, NULL, 16);\n'
        '\t\t\tcontinue;\n'
        '\t\t}\n'
        '\t\tif (strcmp(Tokens, "WaitClick") == 0)\t//0x25: wait for a click, no cursor (added)\n'
        '\t\t{\n'
        '\t\t\tText[TextPosition++] = 0x25;\n'
        '\t\t\tcontinue;\n'
        '\t\t}\n'
        '\t\tif (strcmp(Tokens, "FillScreen") == 0)\t//0x3F XX: whole screen in palette colour XX (added)\n'
        '\t\t{\n'
        '\t\t\tTokens = strtok(NULL, Space);\n'
        '\t\t\tText[TextPosition++] = 0x3F;\n'
        '\t\t\tText[TextPosition++] = (char)strtol(Tokens, NULL, 16);\n'
        '\t\t\tcontinue;\n'
        '\t\t}\n\n'
        '\t\tOPCODES:\n')


FONTTABLE = paths.FONTTABLE_H
E0_OLD = ('\t\t\t\tif ((Characters[0] & 0xF0) == 0xE0)\n\t\t        {\n'
          '\t\t        \tmemcpy(&NMChar, LineData + LDPosition, 3);\t\t//Read next character\n'
          '\t\t        \twhile (NMChar != SPChar)')
E0_NEW = ('\t\t\t\tif ((Characters[0] & 0xF0) == 0xE0)\n\t\t        {\n'
          '\t\t\t\t\tif ((unsigned char)Characters[0] != 0xE2 || JPLookup((const unsigned char *)(LineData + LDPosition)) >= 0)\t//Japanese: the font table (added)\n'
          '\t\t\t\t\t{\n'
          '\t\t\t\t\t\tint JC = JPLookup((const unsigned char *)(LineData + LDPosition));\n'
          '\t\t\t\t\t\tif (JC < 0)\n'
          '\t\t\t\t\t\t{\n'
          '\t\t\t\t\t\t\tprintf("\\nERROR: character not in the game font in scene %02X, line %d", FileNumber, ReverseLines);\n'
          '\t\t\t\t\t\t\treturn(1);\n'
          '\t\t\t\t\t\t}\n'
          '\t\t\t\t\t\tText[TextPosition++] = (char)(JC >> 8);\n'
          '\t\t\t\t\t\tText[TextPosition++] = (char)(JC & 0xFF);\n'
          '\t\t\t\t\t\tLDPosition += 3;\n'
          '\t\t\t\t\t\tgoto RESET_INDEXES;\n'
          '\t\t\t\t\t}\n'
          '\t\t        \tmemcpy(&NMChar, LineData + LDPosition, 3);\t\t//Read next character\n'
          '\t\t        \twhile (NMChar != SPChar && FontIndex < 16)')
INCLUDE_ANCHOR = '#include <stdlib.h>\n'


SPECIAL = {'♥', '…', '‥'}


def jp_table():
    import re
    items = re.findall(r'"((?:[^"\\]|\\.)*)"', open(FONTTABLE, encoding='utf-8').read())
    rows = [f'{{0x{c.encode()[0]:02X},0x{c.encode()[1]:02X},0x{c.encode()[2]:02X},0x{i:04X}}}'
            for i, c in enumerate(items) if i and len(c.encode('utf-8')) == 3 and c not in SPECIAL]
    body = ',\n\t'.join(', '.join(rows[k:k + 6]) for k in range(0, len(rows), 6))
    return ('\n/* game font table (tools/headers/fonttable.h): UTF-8 bytes -> text code (added) */\n'
            f'static const unsigned short JPTable[{len(rows)}][4] = {{\n\t{body}\n}};\n'
            'static int JPLookup(const unsigned char *p)\n{\n'
            f'\tint i;\n\tfor (i = 0; i < {len(rows)}; i++)\n'
            '\t\tif (JPTable[i][0] == p[0] && JPTable[i][1] == p[1] && JPTable[i][2] == p[2])\n'
            '\t\t\treturn JPTable[i][3];\n\treturn -1;\n}\n')


HEART_OLD = '0x5B00, //<3'
HEART_NEW = '0x0001, //<3 (text 0x100: the original font\'s heart, written as bytes 01 00)'


def gcc():
    return os.environ.get('CC', 'gcc')


def main():
    src = open(SRC, encoding='latin-1').read()
    n = src.count(ANCHOR)
    if n != 2:
        sys.exit(f'expected 2 opcode lookups in {SRC}, found {n}')
    os.makedirs(os.path.dirname(OUT_C), exist_ok=True)
    if src.count(HEART_OLD) != 1:
        sys.exit(f'expected one heart entry {HEART_OLD!r} in {SRC}')
    src = src.replace(HEART_OLD, HEART_NEW)
    if src.count(E0_OLD) != 2 or src.count(INCLUDE_ANCHOR) != 1:
        sys.exit(f'unexpected 3-byte character code in {SRC}')
    src = src.replace(E0_OLD, E0_NEW).replace(INCLUDE_ANCHOR, INCLUDE_ANCHOR + jp_table())
    src = src.replace(ANCHOR, RULE)
    src = src.replace('strtol(Tokens, NULL, 16)', '(Tokens ? strtol(Tokens, NULL, 16) : 0)')
    src = src.replace('memcpy(', 'memmove(')
    open(OUT_C, 'w', encoding='latin-1', newline='').write(src)
    g = gcc()
    r = subprocess.run([g, '-m32', '-O1', '-w', '-o', OUT_EXE, OUT_C], capture_output=True, text=True)
    if r.returncode:
        sys.exit(r.stdout + r.stderr)
    print(f'wrote {OUT_EXE}')


if __name__ == '__main__':
    main()
