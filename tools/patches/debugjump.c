#include "game.h"

extern const u8 scene_bitmap[0x2000];
extern const u8 *const prelude[];

#define CMD_ID        0x9C73
#define EDIT_ID       100
#define SPIN_ID       101
#define WM_INITDIALOG 0x110
#define WM_COMMAND    0x111
#define WM_NOTIFY     0x4E
#define WM_SETTEXT    0x0C
#define WM_GETTEXT    0x0D
#define EM_LIMITTEXT  0xC5
#define UDM_SETRANGE32 0x46F
#define UDM_SETPOS32  0x471
#define UDN_DELTAPOS  (-722)
#define IDOK          1
#define IDCANCEL      2
#define MB_ICONEXCLAMATION 0x30
#define STATE_IN_SCENARIO  4

struct nmupdown { HANDLE from; u32 id; int code; int pos; int delta; };

static u32 pending;
static char buf[32];
static char title[96];
int in_prelude;

static int scene_exists(u32 s) { return scene_bitmap[(s & 0xFFFF) >> 3] >> (s & 7) & 1; }

static int parse_hex(const char *s, u32 *out)
{
    u32 v = 0;
    int digits = 0;
    for (; *s; s++) {
        int c = (u8)*s, d;
        if (c == ' ')
            continue;
        if (c >= '0' && c <= '9')
            d = c - '0';
        else if (c >= 'A' && c <= 'F')
            d = c - 'A' + 10;
        else if (c >= 'a' && c <= 'f')
            d = c - 'a' + 10;
        else
            return 0;
        v = v << 4 | d;
        if (++digits > 4)
            return 0;
    }
    if (!digits)
        return 0;
    *out = v;
    return 1;
}

int WINAPI jump_dialog_proc(HANDLE dlg, u32 msg, u32 wp, u32 lp)
{
    switch (msg) {
    case WM_INITDIALOG:
        wsprintfA(buf, "%04X", cur_scene);
        SetDlgItemTextA(dlg, EDIT_ID, buf);
        SendDlgItemMessageA(dlg, EDIT_ID, EM_LIMITTEXT, 4, 0);
        SendDlgItemMessageA(dlg, SPIN_ID, UDM_SETRANGE32, 0, (void *)0xFFFF);
        SendDlgItemMessageA(dlg, SPIN_ID, UDM_SETPOS32, 0, (void *)0x8000);
        return 1;
    case WM_NOTIFY: {
        const struct nmupdown *n = (const struct nmupdown *)lp;
        if (n->id != SPIN_ID || n->code != UDN_DELTAPOS)
            return 0;
        int step = n->delta < 0 ? -1 : 1;
        u32 s;
        SendDlgItemMessageA(dlg, EDIT_ID, WM_GETTEXT, 16, buf);
        if (!parse_hex(buf, &s))
            s = cur_scene;
        do
            s = (s + step) & 0xFFFF;
        while (!scene_exists(s));
        wsprintfA(buf, "%04X", s);
        SetDlgItemTextA(dlg, EDIT_ID, buf);
        return 1;
    }
    case WM_COMMAND:
        if ((u16)wp == IDOK) {
            SendDlgItemMessageA(dlg, EDIT_ID, WM_GETTEXT, 16, buf);
            EndDialog(dlg, 1);
            return 1;
        }
        if ((u16)wp == IDCANCEL) {
            EndDialog(dlg, 0);
            return 1;
        }
        return 0;
    }
    return 0;
}

void jump_command(void)
{
    const char *msg;
    u32 s;
    if (game_state != STATE_IN_SCENARIO)
        msg = "Start or load a game first.";
    else if (DialogBoxParamA(main_hinstance, "JUMP_DIALOG", main_hwnd, (void *)jump_dialog_proc, 0) != 1)
        return;
    else if (!parse_hex(buf, &s))
        msg = "Type the scene number in hexadecimal, e.g. 0303.";
    else if (!scene_exists(s))
        msg = "There is no scene with that number in LVNS3SCN.PAK.";
    else {
        pending = 0x10000 | s;
        restart_flag = 2;
        return;
    }
    MessageBoxA(main_hwnd, msg, "Jump to Scene", MB_ICONEXCLAMATION);
}

void start_pending_scene(void)
{
    if (!pending)
        return;
    int scene = pending & 0xFFFF;
    pending = 0;
    fade_out(6);
    GAME_FN(void, F_RESET_1, (void))();
    GAME_FN(void, F_RESET_2, (void))();
    GAME_FN(void, F_RESET_3, (void))();
    GAME_FN(void, F_RESET_4, (void))();
    log_count = 0;
    cur_scene = 0xFFFF;
    load_scene(scene, 1);
    block_offset = *(u16 *)(mem_lock(scn_mem) + 4);
    mem_unlock(scn_mem);
    if (prelude[scene]) {
        in_prelude = 1;
        run_text(0x10, 0xA, prelude[scene], 0xE5, 0xE4, 0, 0);
        in_prelude = 0;
    }
    text_x = 0x10;
    text_y = 0xA;
}

void show_scene_in_title(int scene)
{
    if (!main_hwnd)
        return;
    wsprintfA(title, "%s  [Scene %04X]", (const char *)A_GAME_TITLE, scene & 0xFFFF);
    SendMessageA(main_hwnd, WM_SETTEXT, 0, title);
}
