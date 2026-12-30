"""scriptwrap.py - word-wrap a TH_Repack script by pixel width using a VWF width table.

Replaces TH_Repack's 42-character AutolinebreakingScript for the VWF build:
  python scriptwrap.py IN_script.txt widths.bin OUT_script.txt [--maxw 590]

* Only text lines (starting with "` ") are touched. Existing '>' breaks are removed and
  re-inserted at spaces so no rendered line exceeds --maxw pixels.
* '@', '|' and '\\' are control codes (zero width). Characters with no glyph slot are reported.
* Each "` " line starts at the left margin (TH_Repack emits a NewLine after it unless the
  next line is WaitPage/CancelNewLine), except a line after CancelNewLine, which continues where
  the previous one ended: it is wrapped from that x (its first word moves to the next row when
  it doesn't fit there).
* Japanese characters (kanji, kana) are measured with their own glyph widths, and a line may
  break between two of them (not before closing marks or small kana, not after opening brackets).
* {*note} in a text line is a translator's note: it is taken out of the line and shown in
  yellow at the bottom of the page, the way the game shows its own notes (018F): last row on
  y 450, the page's text kept above it (a paragraph that would not fit starts the next page).
  In a block that ends without WaitPage (the next block, e.g. the choices, goes on below), the
  note follows its line in yellow instead.
* A line that needs more than one row gets its longest letter runs shortened (4+ identical
  letters, down to 3: "chaaaaaan" -> "chaaan") when that saves a row; otherwise it is kept.
From x = 592 the engine breaks the line before any non-punctuation character (mid-word),
and lines start about 20 px in, so --maxw must stay at or below ~570.
"""
import argparse, os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from knjfont import CHARMAP, EXTENDED, FIXED_GLYPHS

CONTROL = set('@|\\')
NAME_FIELDS = {'D1': ('Fujita', range(0xD1, 0xD7)), 'D8': ('Hiroyuki', range(0xD8, 0xDE)),
               'DF': ('Hiro', range(0xDF, 0xE5)),
               'E6': ('HIRO', range(0xE6, 0xEC)),
               'ED': ('HIROYUKI', range(0xED, 0xF3)),
               'ST': ('H', [0xED])}
NAME_RE = re.compile(r'\{(D1|D8|DF|E6|ED|ST)\}')
TL_RE = re.compile(r'\s*\{(\*[^}]*)\}')


def expand_names(core):
    parts = NAME_RE.split(core[2:])
    if len(parts) == 1:
        return [core]
    out = []
    for i in range(0, len(parts), 2):
        seg = parts[i]
        last = i + 1 >= len(parts)
        if seg or last:
            out.append('` ' + seg)
        if not last:
            if seg:
                out.append('CancelNewLine')
            out += [f'SayName{op:02X}' for op in NAME_FIELDS[parts[i + 1]][1]]
    return out


RUN = re.compile(r'([A-Za-z])\1{3,}')

def _font_table():
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'headers', 'fonttable.h')
    try:
        items = re.findall(r'"((?:[^"\\]|\\.)*)"', open(path, encoding='utf-8').read())
    except OSError:
        return {}
    return {c: i for i, c in enumerate(items)
            if i and len(c.encode('utf-8')) == 3 and c.encode('utf-8')[0] != 0xE2}
JAPANESE = _font_table()
NO_LINE_START = set('、。，．」』）〉》】！？ー…‥ぁぃぅぇぉっゃゅょゎァィゥェォッャュョヮヵヶ々゛゜・：；')
NO_LINE_END = set('「『（〈《【')


def jp_chunks(word):
    out, cur = [], ''
    for i, c in enumerate(word):
        if cur and (c in JAPANESE or cur[-1] in JAPANESE) and c not in NO_LINE_START \
                and cur[-1] not in NO_LINE_END and not (c in JAPANESE and not cur[-1] in JAPANESE
                                                        and cur[-1].isalnum()):
            out.append(cur); cur = c
        else:
            cur += c
    return out + [cur] if cur else out


def wrap_line(body, widths, maxw, unknown, x0=0):
    text = body.replace('>', ' ')
    while '  ' in text:
        text = text.replace('  ', ' ')
    cmap = {**JAPANESE, **CHARMAP, **EXTENDED, **FIXED_GLYPHS}

    def w(s):
        s = NAME_RE.sub(lambda m: NAME_FIELDS[m.group(1)][0], s)
        t = 0
        for c in s:
            if c in CONTROL:
                continue
            idx = cmap.get(c)
            if idx is None:
                unknown.add(c)
                continue
            t += widths[idx]
        return t

    def hard_break(word):
        pieces, piece = [], ''
        for tok in re.findall(r'\{(?:D1|D8|DF|E6|ED|ST)\}|.', word):
            if piece and w(piece + tok) > maxw:
                pieces.append(piece); piece = tok
            else:
                piece += tok
        return pieces + [piece]

    def layout(t):
        out, cur = [], None

        def cap():
            return maxw - (x0 if not out else 0)
        toks = []
        for word in t.split(' '):
            toks += [(c, k > 0) for k, c in enumerate(jp_chunks(word) or [''])]
        for word, glued_jp in toks:
            if cur is None and not out and x0 and w(word) > cap():
                out.append('')
            if w(word) > maxw:
                if cur is not None:
                    out.append(cur); cur = None
                pieces = hard_break(word)
                out += pieces[:-1]; cur = pieces[-1]
                continue
            cand = word if cur is None else cur + ('' if glued_jp else ' ') + word
            if cur is not None and w(cand) > cap():
                out.append(cur); cur = word
            else:
                cur = cand
        out.append(cur or '')
        return out

    out = layout(text)
    t = text
    while len(out) > 1:
        runs = list(RUN.finditer(t))
        if not runs:
            break
        r = max(runs, key=lambda m: len(m.group(0)))
        t = t[:r.start()] + t[r.start() + 1:]
        shorter = layout(t)
        if len(shorter) < len(out):
            out = shorter
            break
    widest = max(w(x) + (x0 if k == 0 else 0) for k, x in enumerate(out))
    return '>'.join(out), widest, w(out[-1]) + (x0 if len(out) == 1 else 0)


class Pager:
    TOP, LINE, LAST_Y = 10, 23, 446
    NOTE_Y = 450

    def __init__(self, gap, line=23):
        self.gap, self.gaps, self.splits = gap, 0, 0
        self.LINE = line
        self.scene, self.overflows = None, []
        self.notes_out, self.inline_out, self.note_warnings = 0, 0, []
        self.reset()

    def bottom(self):
        return self.TOP + self.LINE * (self.lines - 1) + self.gap * max(self.paras - 1, 0)

    def check(self, exp):
        y = self.bottom()
        if y > self.last_y():
            text = ' '.join(l[2:] for l in exp if l.startswith('` '))
            self.overflows.append((self.scene, -(-(y - self.LAST_Y) // self.LINE), text))

    def reset(self):
        self.lines = self.paras = 0
        self.prev = None
        self.cont = False
        self.newrow = False
        self.notes = []

    def note_rows(self, extra=()):
        return sum(r for _, r in list(self.notes) + list(extra))

    def last_y(self, extra=()):
        n = self.note_rows(extra)
        return self.LAST_Y if not n else self.NOTE_Y - self.LINE * n

    def inline_notes(self):
        block = (['NewLine'] if self.cont else []) + ['NazoB4 07'] + ['` ' + body for body, _ in self.notes]
        block += ['NazoB4 01']
        self.inline_out += len(self.notes)
        self.notes_out += len(self.notes)
        self.notes = []
        return block

    def note_block(self, restore=False):
        if not self.notes:
            return []
        y = self.NOTE_Y - self.LINE * (self.note_rows() - 1)
        block = ['SetTextHOffset 02', f'SetTextVOffset {y & 0xFF:02x} {y >> 8:02x}', 'NazoB4 07']
        block += ['` ' + body for body, _ in self.notes]
        block += ['CancelNewLine', 'NazoB4 01']
        if restore:
            y = self.bottom() + (0 if self.cont else self.LINE) if self.lines else self.TOP
            block += ['SetTextHOffset 02', f'SetTextVOffset {y & 0xFF:02x} {y >> 8:02x}']
        self.notes_out += len(self.notes)
        self.notes = []
        return block

    def command(self, core, out=None):
        if core.startswith('ScenarioStart'):
            self.scene = core.split()[1]
        if out is not None and core.startswith(('WaitPage', 'Nazo44')):
            out += self.note_block()
        elif out is not None and core.startswith('EndTextBlk') and self.notes:
            out += self.inline_notes()
        if core.startswith(('*', 'WaitPage', 'Nazo44', 'ScenarioStart', 'ScenarioEnd')):
            self.reset()
        elif core.startswith('CancelNewLine'):
            self.cont = True
        elif core == 'NewLine' and self.cont:
            self.cont, self.newrow = False, True

    def text(self, out, exp, n, notes=()):
        if self.cont:
            self.lines += n - 1
        elif self.newrow:
            self.lines += n
        else:
            if self.prev is not None:
                y = self.TOP + self.LINE * (self.lines + n - 1) + self.gap * self.paras
                if y > self.last_y(notes):
                    if out[self.prev].endswith('@'):
                        out[self.prev] = out[self.prev][:-1]
                    out[self.prev + 1:self.prev + 1] = self.note_block() + ['WaitPage']
                    self.splits += 1
                    self.lines = self.paras = 0
                elif self.gap:
                    out[self.prev + 1:self.prev + 1] = ['CancelNewLine', 'SayNameD7']
                    self.gaps += 1
            self.lines += n; self.paras += 1
        self.cont = self.newrow = False
        self.notes += list(notes)
        self.check(exp)
        if exp[-1].rstrip().endswith('\\') and self.notes:
            exp = exp[:-1] + [exp[-1].rstrip()[:-1]] + self.note_block() + ['` \\']
        out += exp
        self.prev = len(out) - 1
        if exp[-1].rstrip().endswith('\\'):
            self.reset()


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('script'); p.add_argument('widths'); p.add_argument('out')
    p.add_argument('--maxw', type=int, default=570)
    p.add_argument('--line-height', type=int, default=23, help='row step in px (exemenu.py --line-height)')
    p.add_argument('--para-gap', type=int, default=12,
                   help='extra pixels between paragraphs (opcode D7, see exemenu.py PARA_HOOKS)')
    a = p.parse_args()
    widths = open(a.widths, 'rb').read()
    src = open(a.script, encoding='utf-8-sig').read().split('\n')
    unknown, n, widest, names, n_notes = set(), 0, 0, 0, 0
    x_end, squeezed, glued, spaced = 0, 0, 0, 0
    after_click = False
    out = []
    pg = Pager(a.para_gap, a.line_height)
    hpos = vpos = None
    yellow = False
    moved = []
    for ln in src:
        cr = ln.endswith('\r')
        core = ln[:-1] if cr else ln
        if core.startswith('NazoB4'):
            yellow = core.split()[1:2] == ['07']
        if core.startswith(('SetTextHOffset', 'SetTextVOffset')):
            if core.startswith('SetTextH'):
                hpos = len(out)
            else:
                vpos = len(out)
        if core.startswith('` '):
            x0 = x_end if pg.cont else 0
            text = core[2:].replace('/', '／')
            notes = []
            for note in TL_RE.findall(text):
                nb, nw, _ = wrap_line(note.strip(), widths, a.maxw, unknown)
                notes.append((nb, nb.count('>') + 1)); n_notes += 1; widest = max(widest, nw)
            text = TL_RE.sub('', text)
            if x0 and after_click and text[:1] not in (' ', '>'):
                text = ' ' + text
                spaced += 1
            after_click = bool(re.search(r'[@|]\s*$', text))
            maxw = a.maxw
            if not yellow:
                hpos = vpos = None
            if hpos is not None and not x0:
                col = int(out[hpos].split()[1], 16)
                tw = wrap_line(text.replace('>', ' '), widths, 10 ** 6, set())[1]
                if tw > a.maxw - (col - 2) * 8:
                    new = max(2, min(col, (a.maxw - tw) // 8 + 2))
                    moved.append(f'{pg.scene} {col:02x}->{new:02x}')
                    col = new
                    out[hpos] = f'SetTextHOffset {col:02x}' + ('\r' if out[hpos].endswith('\r') else '')
                maxw = a.maxw - (col - 2) * 8
            body, wmax, x_end = wrap_line(text, widths, maxw, unknown, x0)
            if hpos is not None and vpos is not None and not x0 and body.count('>'):
                lo, hi = out[vpos].split()[1:3]; y = int(hi + lo, 16)
                y2 = min(y, pg.NOTE_Y - pg.LINE * body.count('>'))
                if y > 380 and y2 != y:
                    out[vpos] = f'SetTextVOffset {y2 & 0xFF:02x} {y2 >> 8:02x}' + ('\r' if out[vpos].endswith('\r') else '')
            hpos = vpos = None
            squeezed += re.sub('[> ]', '', body) != re.sub('[> ]', '', core[2:])
            glued += bool(x0)
            core = '` ' + body; n += 1; widest = max(widest, wmax)
            exp = expand_names(core)
            names += len(exp) > 1
            pg.text(out, exp, body.count('>') + 1, notes)
            continue
        pg.command(core, out)
        out.append(core + ('\r' if cr else ''))
    open(a.out, 'w', encoding='utf-8', newline='').write('\r\n'.join(l.rstrip('\r') for l in out))
    print(f"wrapped {n} text lines, widest rendered line {widest}px (limit {a.maxw}), {names} lines print the player's names")
    print(f"{glued} lines continue another line (CancelNewLine), {spaced} of them after a click (a space added), "
          f"{squeezed} shortened letter runs to save a row")
    print(f"paragraph gap {a.para_gap}px: {pg.gaps} gaps, {pg.splits} pages split to fit the screen")
    if n_notes:
        print(f"translator's notes ({{*...}}): {n_notes} found, {pg.notes_out - pg.inline_out} at the bottom of "
              f"their page, {pg.inline_out} under their line (a block the next text continues)")
        if pg.note_warnings:
            print('  notes at a block end in the middle of a row (the next text may start at the wrong '
                  'column): ' + ', '.join(pg.note_warnings))
    if moved:
        print(f"original asides moved left to fit (scene col old->new): {', '.join(moved)}")
    if pg.overflows:
        print(f'{len(pg.overflows)} text lines still run past the bottom of the screen:')
        for scene, rows, text in pg.overflows[:20]:
            print(f'  {scene}: {rows} row(s) too low: {text[:70]}')
    if unknown:
        print('characters without a glyph slot (TH_Repack will reject them): ' + ''.join(sorted(unknown)))


if __name__ == '__main__':
    main()
