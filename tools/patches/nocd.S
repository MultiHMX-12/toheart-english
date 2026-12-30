#include "game.h"
        .intel_syntax noprefix
        .text

        .globl waitpage, log_scene, log_text, title_menu, ingame_menu, datadir

waitpage:
        pushad
        push    esi
        call    wait_page
        add     esp, 4
        popad
        jmp     0x41ED81

log_scene:
        movzx   eax, word ptr [esi + A_LOG]
        and     eax, 0x7FFF
        push    eax
        call    0x4213D0
        jmp     0x421028

log_text:
        lea     ecx, [esi + A_LOG]
        push    ecx
        push    eax
        call    log_entry_text
        add     esp, 8
        push    0xE4
        push    0xE5
        push    eax
        jmp     0x421051

title_menu:
        add     esp, 4
        push    ecx
        push    edx
        push    eax
        call    title_item
        mov     ebx, eax
        pop     eax
        pop     edx
        pop     ecx
        jmp     0x4131EF

ingame_menu:
        push    ecx
        push    edx
        movsx   eax, ax
        push    eax
        call    ingame_item
        add     esp, 4
        pop     edx
        pop     ecx
        cmp     eax, 9
        jmp     0x416DC1

datadir:
        call    exe_folder_as_data_dir
        jmp     0x41FB08
