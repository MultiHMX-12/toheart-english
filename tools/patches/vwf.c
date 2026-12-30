#include "vwf.h"

u16 last_glyph;

int glyph_width(void)
{
    return width_of(last_glyph);
}
