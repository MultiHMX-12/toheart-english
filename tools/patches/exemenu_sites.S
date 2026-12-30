#include "game.h"
        .intel_syntax noprefix

.macro jmp_short at, to
        .byte   0xEB, \to - (\at + 2)
.endm
.macro jne_short at, to
        .byte   0x75, \to - (\at + 2)
.endm

        .section .at_41ddf2, "ax"
        add     word ptr [A_TEXT_Y], LINE_HEIGHT
        .section .at_41de13, "ax"
        add     word ptr [A_TEXT_Y], LINE_HEIGHT
        .section .at_41ec85, "ax"
        add     word ptr [A_TEXT_Y], LINE_HEIGHT
        .section .at_41ecf4, "ax"
        add     word ptr [A_TEXT_Y], LINE_HEIGHT
        .section .at_41f0a4, "ax"
        mov     ebx, LINE_HEIGHT
        .section .at_41f299, "ax"
        mov     ebx, LINE_HEIGHT
        .section .at_41f4a9, "ax"
        add     eax, LINE_HEIGHT
        .section .at_41f4b7, "ax"
        add     eax, LINE_HEIGHT
        .section .at_41f638, "ax"
        add     ecx, LINE_HEIGHT
        .section .at_41f68f, "ax"
        add     eax, LINE_HEIGHT

        .section .at_412947, "ax"
        push    0x96 + 0x1E + LINE_HEIGHT
        .section .at_412999, "ax"
        push    0xFA + 0x1E + LINE_HEIGHT

        .section .at_41a08d, "ax"
        nop
        nop
        .section .at_41a6d9, "ax"
        nop
        nop
        .section .at_41a091, "ax"
        nop
        nop
        .section .at_41a6dd, "ax"
        nop
        nop

        .section .at_41b3e9, "ax"
        cmp     esi, 6 * 20
        .fill   3, 1, 0x90
        .section .at_41b448, "ax"
        cmp     esi, 6 * 20
        .fill   3, 1, 0x90

        .section .at_419b83, "ax"
        mov     eax, dword ptr [esp + 0x18]
        mov     dword ptr [esp + 0x30], eax
        mov     eax, dword ptr [esp + 0x1C]
        mov     dword ptr [esp + 0x34], eax
        mov     eax, dword ptr [esp + 0x20]
        mov     dword ptr [esp + 0x38], eax
        .fill   3, 1, 0x90
        .section .at_419bb7, "ax"
        jne_short 0x419BB7, 0x419B68
        .section .at_419c26, "ax"
        .fill   5, 1, 0x90
        .section .at_419c41, "ax"
        push    0xAA
        .section .at_419cb6, "ax"
        jmp_short 0x419CB6, 0x419CE5
        .section .at_419d08, "ax"
        push    0xAA
