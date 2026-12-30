#include "game.h"
        .intel_syntax noprefix
        .text

        .globl save1, save2, save3
save1:
        mov     word ptr [last_glyph], di
        test    di, di
        jnz     1f
        mov     dword ptr [esp], 0x41ECD1
1:      ret

save2:
        mov     word ptr [last_glyph], ax
        test    ax, ax
        jnz     1f
        mov     dword ptr [esp], 0x41F2FC
1:      ret

save3:
        mov     word ptr [last_glyph], ax
        test    ax, ax
        jnz     1f
        mov     dword ptr [esp], 0x41F674
1:      ret

        .globl adv1, adv2, adv3
adv1:
        push    ecx
        push    edx
        call    glyph_width
        add     ax, word ptr [A_TEXT_X]
        pop     edx
        pop     ecx
        ret

adv2:
        push    eax
        push    ecx
        push    edx
        call    glyph_width
        add     di, ax
        pop     edx
        pop     ecx
        pop     eax
        cmp     di, 0x268
        ret

adv3:
        push    eax
        push    ecx
        push    edx
        call    glyph_width
        add     edi, eax
        pop     edx
        pop     ecx
        pop     eax
        cmp     di, 0x268
        ret
