#ifndef GAME_H
#define GAME_H

#define A_CUR_SCENE      0x439B20
#define A_BLOCK          0x439B1E
#define A_LOG_COUNT      0x439E1E
#define A_LOG            0x439E22
#define A_PAGE_START     0x43E2D2
#define A_TEXT_X         0x439C14
#define A_TEXT_Y         0x439C16
#define A_STATE          0x440C80
#define A_RESTART        0x441462
#define A_SCN_MEM        0x440C30
#define A_HWND           0x4371B4
#define A_HINSTANCE      0x441054
#define A_DATA_DIR       0x4371C0
#define A_SCREEN         0x43964C
#define A_BACKGROUND     0x440430
#define A_FIRST_NAMES    0x439906
#define A_NICK_NAMES     0x439920
#define A_GAME_TITLE     0x42D544

#define F_DRAW_GLYPH     0x413830
#define F_RESTORE_RECT   0x420950
#define F_CLEAR_TEXT     0x40A180
#define F_FADE_OUT       0x406F20
#define F_LOAD_SCENE     0x410BF0
#define F_LOCK           0x412090
#define F_UNLOCK         0x4120A0
#define F_RUN_TEXT       0x41DC90
#define F_RESET_1        0x421AB0
#define F_RESET_2        0x419260
#define F_RESET_3        0x4196E0
#define F_RESET_4        0x419830

#define I_GetModuleFileNameA   0x427108
#define I_SendMessageA         0x427194
#define I_wsprintfA            0x4271A0
#define I_EndDialog            0x4271A4
#define I_MessageBoxA          0x4271AC
#define I_DialogBoxParamA      0x4271F8
#define I_SendDlgItemMessageA  0x427210
#define I_SetDlgItemTextA      0x427218

#ifndef __ASSEMBLER__
typedef unsigned char  u8;
typedef unsigned short u16;
typedef unsigned int   u32;
typedef void *HANDLE;

#define VAR(type, addr)  (*(type *)(addr))
#define cur_scene        VAR(u16, A_CUR_SCENE)
#define block_offset     VAR(u16, A_BLOCK)
#define log_count        VAR(u16, A_LOG_COUNT)
#define page_start       VAR(u16, A_PAGE_START)
#define text_x           VAR(u16, A_TEXT_X)
#define text_y           VAR(u16, A_TEXT_Y)
#define game_state       VAR(u16, A_STATE)
#define restart_flag     VAR(u16, A_RESTART)
#define scn_mem          VAR(HANDLE, A_SCN_MEM)
#define main_hwnd        VAR(HANDLE, A_HWND)
#define main_hinstance   VAR(HANDLE, A_HINSTANCE)
#define data_dir         ((char *)A_DATA_DIR)
#define screen_surface   VAR(void *, A_SCREEN)
#define back_surface     VAR(void *, A_BACKGROUND)

struct log_entry { u16 scene, block; };
#define text_log         ((struct log_entry *)A_LOG)
#define LOG_MAX          2000

struct rect { int left, top, right, bottom; };

#define GAME_FN(ret, addr, args)  ((ret (*) args)(addr))
#define draw_glyph    GAME_FN(void, F_DRAW_GLYPH, (int x, int y, int glyph, int colour, int shadow))
#define restore_rect  GAME_FN(void, F_RESTORE_RECT, (void *screen, void *background, struct rect *r))
#define clear_text    GAME_FN(void, F_CLEAR_TEXT, (void))
#define fade_out      GAME_FN(void, F_FADE_OUT, (int effect))
#define load_scene    GAME_FN(void, F_LOAD_SCENE, (int scene, int flag))
#define mem_lock      GAME_FN(u8 *, F_LOCK, (HANDLE h))
#define mem_unlock    GAME_FN(void, F_UNLOCK, (HANDLE h))
#define run_text      GAME_FN(void, F_RUN_TEXT, (int x, int y, const u8 *text, int colour, int shadow, int a6, int a7))

#define WINAPI __attribute__((stdcall))
#define IMPORT(ret, slot, args)  (*(ret (WINAPI **) args)(slot))
#define GetModuleFileNameA   IMPORT(u32, I_GetModuleFileNameA, (HANDLE mod, char *buf, u32 size))
#define SendMessageA         IMPORT(int, I_SendMessageA, (HANDLE hwnd, u32 msg, u32 wp, const void *lp))
#define EndDialog            IMPORT(int, I_EndDialog, (HANDLE dlg, int result))
#define MessageBoxA          IMPORT(int, I_MessageBoxA, (HANDLE hwnd, const char *text, const char *title, u32 type))
#define DialogBoxParamA      IMPORT(int, I_DialogBoxParamA, (HANDLE inst, const char *name, HANDLE parent, void *proc, u32 lp))
#define SendDlgItemMessageA  IMPORT(int, I_SendDlgItemMessageA, (HANDLE dlg, int id, u32 msg, u32 wp, const void *lp))
#define SetDlgItemTextA      IMPORT(int, I_SetDlgItemTextA, (HANDLE dlg, int id, const char *text))
#define wsprintfA            (*(int (**)(char *, const char *, ...))(I_wsprintfA))
#endif

#endif
