#include "game.h"
        .intel_syntax noprefix
        .text

        .globl text_style
text_style:
        pushfd
        pushad
        cld
        movzx   eax, byte ptr [ebp + 0x18]
        push    eax
        movzx   eax, byte ptr [ebp + 0x14]
        push    eax
        push    dword ptr [ebp + 0xC]
        push    dword ptr [ebp + 8]
        call    draw_text_shadow
        add     esp, 16
        popad
        popfd
        jmp     0x413A6F

        .globl para_main, para_r1, para_r2
para_main:
        cmp     eax, 0xD7 - 0x25
        je      1f
        mov     dl, byte ptr [eax + 0x41EF44]
        jmp     dword ptr [edx*4 + 0x41EDF4]
1:      cmp     word ptr [esp + 0x18], 0
        jne     0x41ED81
        add     word ptr [A_TEXT_Y], PARA_GAP
        jmp     0x41DDFF

para_r1:
        cmp     ecx, 0xD7 - 0x3C
        je      1f
        mov     dl, byte ptr [ecx + 0x41F37C]
        jmp     dword ptr [edx*4 + 0x41F33C]
1:      test    bp, bp
        jne     0x41F0B7
        add     word ptr [A_TEXT_Y], PARA_GAP
        jmp     0x41F114

para_r2:
        cmp     ecx, 0xB3 - 0x3C
        je      0x41F697
        cmp     ecx, 0xD7 - 0x3C
        je      1f
        mov     dl, byte ptr [ecx + 0x41F6F0]
        jmp     dword ptr [edx*4 + 0x41F6B0]
1:      test    bp, bp
        jne     0x41F45F
        add     dword ptr [esp + 0x1C], PARA_GAP
        jmp     0x41F4AE
