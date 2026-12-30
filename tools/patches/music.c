#include "game.h"

#define NO_BLOCK       ((u8 *)0x42CDE4)
#define DIGIT_ZERO     VAR(u8, 0x42D1B1)
#define song_titles    ((const u8 **)0x42D128)
#define song_composer  ((const short *)0x42BBE0)
#define composers      ((const u8 **)0x42CE74)
#define screen_rect    ((struct rect *)0x441870)
#define set_rect       GAME_FN(void, 0x420690, (struct rect *r, int left, int top, int right, int bottom))
#define flush_rect     GAME_FN(void, 0x420CF0, (struct rect *r))

#define NUMBER_X       0xF0
#define COMPOSER_X     0x150
#define TITLE_X        COMPOSER_X
#define ROW_RIGHT      0x25A
#define ROW_H          0x19
#define COMPOSER_DY    (0x1E + LINE_HEIGHT)
#define FILL           0xE5
#define SHADOW         0xE4

static void restore(int left, int top, int right, int bottom)
{
    set_rect(screen_rect, left, top, right, bottom);
    restore_rect(screen_surface, back_surface, screen_rect);
}

void music_row(u32 song, u32 y)
{
    song &= 0xFFFF;
    y &= 0xFFFF;
    NO_BLOCK[9] = DIGIT_ZERO + song / 10;
    NO_BLOCK[11] = DIGIT_ZERO + song % 10;
    restore(NUMBER_X, y, TITLE_X, y + ROW_H);
    restore(TITLE_X, y, ROW_RIGHT, y + COMPOSER_DY);
    restore(COMPOSER_X, y + COMPOSER_DY, ROW_RIGHT, y + COMPOSER_DY + ROW_H);
    run_text(NUMBER_X, y, NO_BLOCK, FILL, SHADOW, 0, 0);
    run_text(TITLE_X, y, song_titles[song], FILL, SHADOW, 0, 0);
    run_text(COMPOSER_X, y + COMPOSER_DY, composers[song_composer[song]], FILL, SHADOW, 0, 0);
    set_rect(screen_rect, NUMBER_X, y, ROW_RIGHT, y + COMPOSER_DY + ROW_H);
    flush_rect(screen_rect);
}
