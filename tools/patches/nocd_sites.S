        .intel_syntax noprefix

.macro jmp_short at, to
        .byte   0xEB, \to - (\at + 2)
.endm

        .section .at_418496, "ax"
        jmp     0x41857B
        nop

        .section .at_414e5b, "ax"
        nop
        nop
        .section .at_414e70, "ax"
        jmp_short 0x414E70, 0x414E7E
        .section .at_415246, "ax"
        nop
        nop
        .section .at_415255, "ax"
        nop
        nop
        .section .at_41561d, "ax"
        .fill   6, 1, 0x90
        .section .at_41562e, "ax"
        .fill   6, 1, 0x90

        .section .at_413abd, "ax"
        xor     esi, esi
        jmp_short 0x413ABF, 0x413AE9

        .section .at_412e4b, "ax"
        mov     eax, 6

        .section .at_4130f0, "ax"
        push    5
        .section .at_416c44, "ax"
        lea     ecx, [ecx + ecx + 7]
        .section .at_416c26, "ax"
        mov     byte ptr [0x42D5FB], al
