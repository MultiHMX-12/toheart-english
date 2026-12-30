#include "game.h"
        .intel_syntax noprefix
        .text

        .globl blit, blit_orig
blit:
        test    word ptr [esp + 0xC], 0x8000
        jnz     draw_glyph_pair
blit_orig:
        push    ebp
        mov     ebp, esp
        push    ecx
        push    ebx
        jmp     0x413835

        .globl type, commit, ndraw, nright, ndel

type:
        movzx   eax, ax
        push    eax
        lea     ecx, [esp + 4 + 4 + 0x18]
        push    ecx
        lea     ecx, [esp + 8 + 4 + 0x30]
        push    ecx
        call    type_letter
        add     esp, 12
        mov     esi, eax
        ret

commit:
        push    eax
        push    ecx
        push    edx
        push    dword ptr [esp + 12 + 4 + 0x10C]
        lea     eax, [esp + 16 + 4 + 0x30]
        push    eax
        call    commit_name
        add     esp, 8
        pop     edx
        pop     ecx
        pop     eax
        ret

ndraw:
        jmp     draw_name_field

nright:
        lea     eax, [esp + 0x18]
        push    eax
        lea     eax, [esp + 4 + 0x30]
        push    eax
        call    name_right
        add     esp, 8
        mov     esi, dword ptr [esp + 0x18]
        test    eax, eax
        jnz     redraw
        jmp     0x41A6C4

ndel:
        lea     eax, [esp + 0x18]
        push    eax
        lea     eax, [esp + 4 + 0x30]
        push    eax
        call    name_delete
        add     esp, 8
        mov     esi, dword ptr [esp + 0x18]
        test    eax, eax
        jnz     redraw
        jmp     0x41A6C4

redraw:
        push    0
        push    0
        push    0x1E0
        push    0x280
        push    0x441870
        call    0x420690
        push    dword ptr [esp + 0x2C]
        lea     edx, [esp + 0x48]
        push    edx
        jmp     0x41A6B2

.macro NAME_X name, out_slot, base, cells_lea, idx
        .globl \name
\name:
        push    eax
        push    ecx
        push    edx
        \cells_lea
        push    \idx
        push    ecx
        call    name_width
        add     esp, 8
        add     eax, \base
        mov     dword ptr [esp + \out_slot], eax
        pop     edx
        pop     ecx
        pop     eax
        ret
.endm
NAME_X confirm_surname,  0, 0x140, "lea ecx, [esp + 0x18 + 16]", esi
NAME_X confirm_given,    4, 0x140, "lea ecx, [esp + 0x28 + 16]", esi
NAME_X confirm_reading,  8, 0x140, "lea ecx, [esp + 0x3C + 16]", esi
NAME_X confirm_nickname, 0, 0x140, "lea ecx, [esp + 0x30 + 16]", esi
NAME_X save_slot,        8, 0x110, "mov ecx, ebp", ebx

        .globl jload, jscreen
jload:
        push    ecx
        push    edx
        push    esi
        call    fix_loaded_names
        add     esp, 4
        pop     edx
        pop     ecx
        lea     eax, [esi + 0xC0]
        ret

jscreen:
        push    eax
        push    ecx
        push    edx
        lea     eax, [esp + 12 + 4]
        push    eax
        call    fix_screen_names
        add     esp, 4
        pop     edx
        pop     ecx
        pop     eax
        jmp     0x421BD0

.macro CAPS name, reg, base
        .globl \name
\name:
        push    eax
        push    ecx
        push    edx
        movzx   eax, word ptr [\reg*2 + \base]
        push    eax
        call    name_caps
        add     esp, 4
        .ifc \reg, edi
        mov     edi, eax
        pop     edx
        pop     ecx
        pop     eax
        .else
        pop     edx
        pop     ecx
        add     esp, 4
        .endif
        ret
.endm
CAPS caps_di,      edi, A_FIRST_NAMES
CAPS caps_ax,      eax, A_FIRST_NAMES
CAPS caps_di_nick, edi, A_NICK_NAMES
CAPS caps_ax_nick, eax, A_NICK_NAMES
