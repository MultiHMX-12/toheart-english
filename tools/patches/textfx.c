#include "game.h"

#define ROW  (-640)

static int lit(const u8 *bits, int row, int col)
{
    return bits[row * BPR + (col >> 3)] << (col & 7) & 0x80;
}

void draw_text_shadow(const u8 *bits, u8 *dest, int fill, int shadow)
{
    for (int pass = 0; pass < 2; pass++)
        for (int row = 0; row < 24; row++)
            for (int col = 0; col < 8 * BPR; col++) {
                if (!lit(bits, row, col))
                    continue;
                u8 *p = dest + row * ROW + col;
#ifdef SHADOW_OUTLINE
                if (pass == 0) {
                    p[0] = p[1] = p[2] = shadow;
                    p[ROW] = p[ROW + 2] = shadow;
                    p[2 * ROW] = p[2 * ROW + 1] = p[2 * ROW + 2] = shadow;
                } else
                    p[ROW + 1] = fill;
#else
                if (pass == 0) {
                    for (int dy = 1; dy <= SHADOW_SIZE; dy++)
                        for (int dx = 1; dx <= SHADOW_SIZE; dx++)
                            p[dy * ROW + dx] = shadow;
                } else
                    p[0] = fill;
#endif
            }
}
