#ifndef VWF_H
#define VWF_H
#include "game.h"

#define NGLYPH     2771
#define DEFAULT_W  11
#define PAIR       0x8000

extern const u8 width_table[NGLYPH];

static inline int pair_first(u32 g)  { return (g >> 7) & 0x7F; }
static inline int pair_second(u32 g) { return g & 0x7F; }

static inline int width_of(u32 g)
{
    if (g & PAIR)
        return width_table[pair_first(g)] + width_table[pair_second(g)];
    return g < NGLYPH ? width_table[g] : DEFAULT_W;
}
#endif
