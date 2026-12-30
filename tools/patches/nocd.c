#include "game.h"

extern const u8 op_len[256];

#define OP_END_BLOCK   0xAF
#define OP_PARA_BREAK  0xD7
#define OP_SAYNAME_LO  0xD1
#define OP_SAYNAME_HI  0xEF

static int text_follows(const u8 *p)
{
    for (int n = 64; n; n--) {
        u8 op = *p;
        if (op < 0x20)
            return 1;
        if (op == OP_END_BLOCK)
            return 0;
        if (op == OP_PARA_BREAK) {
            p++;
            continue;
        }
        if (op >= OP_SAYNAME_LO && op <= OP_SAYNAME_HI)
            return 1;
        if (!op_len[op])
            return 0;
        p += op_len[op];
    }
    return 0;
}

void wait_page(const u8 *p)
{
    clear_text();
    if (!text_follows(p))
        return;
    u32 n = log_count;
    if (n == 0 || n >= LOG_MAX)
        return;
    text_log[n].scene = cur_scene | 0x8000;
    text_log[n].block = page_start;
    log_count++;
}

const u8 *log_entry_text(const u8 *text, const struct log_entry *e)
{
    if (e->scene & 0x8000)
        return text + e->block;
    return text + ((const u16 *)text)[e->block + 1];
}

int title_item(int shown)
{
    return (short)shown >= 3 ? shown + 1 : shown;
}

int ingame_item(int shown)
{
    return shown >= 5 ? shown + 1 : shown;
}

void exe_folder_as_data_dir(void)
{
    char *p = data_dir + GetModuleFileNameA(0, data_dir, 0x100);
    while (--p >= data_dir)
        if (*p == '\\') {
            *p = 0;
            break;
        }
}
