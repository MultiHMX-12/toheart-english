#include "game.h"
        .intel_syntax noprefix
        .text
        .globl cmdhook, mainloop, titlehook, redrawhook

cmdhook:
        cmp     esi, 0x9C73
        je      1f
        lea     eax, [esi - 0x9C40]
        cmp     eax, 0x32
        jmp     0x4153A2
1:      pushad
        call    jump_command
        popad
        jmp     0x41615E

mainloop:
        mov     word ptr [A_STATE], si
        pushfd
        pushad
        call    start_pending_scene
        popad
        popfd
        jmp     0x41237A

titlehook:
        mov     word ptr [A_CUR_SCENE], bp
        pushfd
        pushad
        movzx   eax, bp
        push    eax
        call    show_scene_in_title
        add     esp, 4
        popad
        popfd
        jmp     0x410D6B

redrawhook:
        cmp     dword ptr [in_prelude], 0
        je      1f
        ret
1:      push    ecx
        mov     eax, dword ptr [0x440C7C]
        jmp     0x41F046
