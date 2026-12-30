#include "vwf.h"

#define EMPTY      0x102
#define NO_LETTER  0xFFFF
#define CELLS      6
#define MAX_LETTERS 12
#define PAIR_LO    0x02
#define PAIR_HI    0x40
#define RED        0xE8
#define WHITE      0xE5
#define SHADOW     0xE4

static int pairable(u32 g) { return g >= PAIR_LO && g < PAIR_HI; }
static u16 make_pair(u32 a, u32 b) { return PAIR | a << 7 | b; }

void blit_orig(int x, int y, int glyph, int colour, int shadow);

void draw_glyph_pair(int x, int y, int glyph, int colour, int shadow)
{
    int a = pair_first(glyph), b = pair_second(glyph);
    blit_orig(x, y, a, colour, shadow);
    blit_orig(x + width_table[a], y, b, colour, shadow);
}

static int unpack(const u16 *cells, u16 *letters)
{
    int n = 0;
    for (int i = 0; i < CELLS; i++) {
        u32 c = cells[i];
        if (c == EMPTY || c == NO_LETTER)
            continue;
        if (c & PAIR) {
            letters[n++] = pair_first(c);
            c = pair_second(c);
        }
        letters[n++] = c;
    }
    return n;
}

static int pack(const u16 *letters, int n, u16 *cells)
{
    if ((unsigned)n > MAX_LETTERS)
        return 0;
    if (n <= CELLS) {
        int i = 0;
        for (; i < n; i++)
            cells[i] = letters[i];
        for (; i < CELLS; i++)
            cells[i] = EMPTY;
        return 1;
    }
    int singles = 2 * CELLS - n;
    for (int i = singles; i < n; i++)
        if (!pairable(letters[i]))
            return 0;
    for (int i = 0; i < singles; i++)
        cells[i] = letters[i];
    for (int i = singles, c = singles; i < n; i += 2, c++)
        cells[c] = make_pair(letters[i], letters[i + 1]);
    return 1;
}

static void copy_cells(u16 *to, const u16 *from)
{
    for (int i = 0; i < CELLS; i++)
        to[i] = from[i];
}

int type_letter(u16 *cells, int *cursor, int glyph)
{
    u16 letters[16], packed[CELLS];
    int n = unpack(cells, letters), c = *cursor;
    if (c >= n) {
        if (n >= MAX_LETTERS)
            return *cursor;
        n++;
    }
    letters[c] = glyph;
    if (!pack(letters, n, packed))
        return *cursor;
    copy_cells(cells, packed);
    c++;
    if (c >= MAX_LETTERS)
        c = MAX_LETTERS - 1;
    return *cursor = c;
}

int name_right(const u16 *cells, int *cursor)
{
    u16 letters[16];
    int n = unpack(cells, letters);
    if (*cursor >= n || *cursor >= MAX_LETTERS - 1)
        return 0;
    ++*cursor;
    return 1;
}

int name_delete(u16 *cells, int *cursor)
{
    u16 letters[16], packed[CELLS];
    int n = unpack(cells, letters);
    if (!n)
        return 0;
    int at = *cursor < n ? *cursor : n - 1;
    for (int i = at; i + 1 < n; i++)
        letters[i] = letters[i + 1];
    if (!pack(letters, n - 1, packed))
        return 0;
    copy_cells(cells, packed);
    *cursor = at;
    return 1;
}

void draw_name_field(const u16 *cells, int cursor)
{
    struct rect field = { 0xB0, 0x18, 0x197, 0x31 };
    u16 letters[16];
    restore_rect(screen_surface, back_surface, &field);
    int n = unpack(cells, letters), x = 0xB0;
    for (int i = 0; i < n; i++) {
        draw_glyph(x, 0x18, letters[i], i == cursor ? RED : WHITE, SHADOW);
        x += width_table[letters[i]];
    }
    if (n < MAX_LETTERS && cursor == n)
        draw_glyph(x, 0x18, NAME_CARET, RED, SHADOW);
}

void commit_name(const u16 *cells, u16 *dest)
{
    u16 letters[16];
    int count = 0, n = 0;
    for (int i = 0; i < CELLS; i++)
        if (cells[i] != EMPTY)
            count += cells[i] & PAIR ? 2 : 1;
    for (int i = 0; i < CELLS; i++) {
        u32 c = cells[i];
        if (c == EMPTY)
            continue;
        if (c & PAIR) {
            letters[n++] = pair_first(c);
            c = pair_second(c);
        }
        letters[n++] = c;
    }
    if (count <= CELLS) {
        int i = 0;
        for (; i < n; i++)
            dest[i] = letters[i];
        for (; i < CELLS; i++)
            dest[i] = NO_LETTER;
        return;
    }
    int singles = 2 * CELLS - n;
    for (int i = singles; i < n; i++)
        if (!pairable(letters[i])) {
            for (int k = 0; k < CELLS; k++)
                dest[k] = cells[k] == EMPTY ? NO_LETTER : cells[k];
            return;
        }
    int d = 0;
    for (int i = 0; i < singles; i++)
        dest[d++] = letters[i];
    for (int i = singles; i < n; i += 2)
        dest[d++] = make_pair(letters[i], letters[i + 1]);
}

int name_width(const u16 *cells, int count)
{
    int x = 0;
    for (int i = 0; i < count; i++) {
        u32 c = cells[i];
        if (c == NO_LETTER)
            continue;
        x += c == EMPTY ? 8 * BPR : width_of(c);
    }
    return x;
}

static int latin_cell(u32 c)
{
    static const u16 punct[] = { 0xA8D, 0xA94, 0xA98, 0xA9A, 0xA9B, 0xAA7 };
    if (c == NO_LETTER || c == EMPTY || (c & PAIR) || c < 0x40)
        return 1;
    if (c < 0xE7)
        return 0;
    if (c <= 0xF2)
        return 1;
    for (unsigned i = 0; i < sizeof punct / sizeof *punct; i++)
        if (c == punct[i])
            return 1;
    return 0;
}

static void fix_field(u16 *field, const u8 *default_be)
{
    for (int i = 0; i < CELLS; i++)
        if (!latin_cell(field[i])) {
            for (int k = 0; k < CELLS; k++) {
                u16 g = default_be[2 * k] << 8 | default_be[2 * k + 1];
                field[k] = g == EMPTY ? NO_LETTER : g;
            }
            return;
        }
}

#define DEFAULT_SURNAME   ((const u8 *)0x42F1F8)
#define DEFAULT_GIVEN     ((const u8 *)0x42F204)
#define DEFAULT_NICKNAME  ((const u8 *)0x42F210)
#define DEFAULT_READING   ((const u8 *)0x42F21C)
#define DEFAULT_READING_K ((const u8 *)0x42F228)

void fix_loaded_names(u8 *save)
{
    u16 *f = (u16 *)(save + 0xB4);
    fix_field(f, DEFAULT_SURNAME);
    fix_field(f + 6, DEFAULT_GIVEN);
    fix_field(f + 12, DEFAULT_NICKNAME);
    fix_field(f + 18, DEFAULT_READING);
    fix_field(f + 24, DEFAULT_READING_K);
}

void fix_screen_names(u8 *frame)
{
    fix_field((u16 *)(frame + 0x0C), DEFAULT_SURNAME);
    fix_field((u16 *)(frame + 0x18), DEFAULT_GIVEN);
    fix_field((u16 *)(frame + 0x24), DEFAULT_NICKNAME);
    fix_field((u16 *)(frame + 0x30), DEFAULT_READING);
}

static u32 upper(u32 g) { return g >= 0x1C && g <= 0x35 ? g - 0x1A : g; }

u32 name_caps(u32 g)
{
    if (g == NO_LETTER)
        return g;
    if (g & PAIR)
        return make_pair(upper(pair_first(g)), upper(pair_second(g)));
    return upper(g);
}
