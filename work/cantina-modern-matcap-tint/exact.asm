00650fe0 4154                     push r12
00650fe2 4157                     push r15
00650fe4 4883ec38                 sub rsp, 0x38
00650fe8 48895c2450               mov qword ptr [rsp + 0x50], rbx
00650fed 4c8bf9                   mov r15, rcx
00650ff0 48896c2458               mov qword ptr [rsp + 0x58], rbp
00650ff5 4881c100030000           add rcx, 0x300
00650ffc 4889742460               mov qword ptr [rsp + 0x60], rsi
00651001 4d8be0                   mov r12, r8
00651004 48897c2430               mov qword ptr [rsp + 0x30], rdi
00651009 4c896c2428               mov qword ptr [rsp + 0x28], r13
0065100e 4c89742420               mov qword ptr [rsp + 0x20], r14
00651013 4c8bf2                   mov r14, rdx
00651016 e85503c700               call 0x12c1370
0065101b 4d8b6f38                 mov r13, qword ptr [r15 + 0x38]
0065101f 498db7c0020000           lea rsi, [r15 + 0x2c0]
00651026 33ff                     xor edi, edi
00651028 4d85ed                   test r13, r13
0065102b 0f84cf000000             je 0x651100
00651031 498b5f28                 mov rbx, qword ptr [r15 + 0x28]
00651035 498b6e20                 mov rbp, qword ptr [r14 + 0x20]
00651039 4883c308                 add rbx, 8
0065103d 0f1f00                   nop dword ptr [rax]
00651040 483b6b18                 cmp rbp, qword ptr [rbx + 0x18]
00651044 0f85a6000000             jne 0x6510f0
0065104a 4881fd80000000           cmp rbp, 0x80
00651051 7723                     ja 0x651076
00651053 488b03                   mov rax, qword ptr [rbx]
00651056 49394608                 cmp qword ptr [r14 + 8], rax
0065105a 750e                     jne 0x65106a
0065105c 488b4308                 mov rax, qword ptr [rbx + 8]
00651060 49394610                 cmp qword ptr [r14 + 0x10], rax
00651064 7504                     jne 0x65106a
00651066 b001                     mov al, 1
00651068 eb02                     jmp 0x65106c
0065106a 32c0                     xor al, al
0065106c 84c0                     test al, al
0065106e 0f847c000000             je 0x6510f0
00651074 eb3f                     jmp 0x6510b5
00651076 40f6c53f                 test bpl, 0x3f
0065107a 41b800000000             mov r8d, 0
00651080 488bc5                   mov rax, rbp
00651083 ba00000000               mov edx, 0
00651088 410f95c0                 setne r8b
0065108c 48c1e806                 shr rax, 6
00651090 4c03c0                   add r8, rax
00651093 7420                     je 0x6510b5
00651095 498b4608                 mov rax, qword ptr [r14 + 8]
00651099 4c8b0b                   mov r9, qword ptr [rbx]
0065109c 4c2bc8                   sub r9, rax
0065109f 90                       nop
006510a0 498b0c01                 mov rcx, qword ptr [r9 + rax]
006510a4 483908                   cmp qword ptr [rax], rcx
006510a7 7547                     jne 0x6510f0
006510a9 48ffc2                   inc rdx
006510ac 4883c008                 add rax, 8
006510b0 493bd0                   cmp rdx, r8
006510b3 72eb                     jb 0x6510a0
006510b5 4885f6                   test rsi, rsi
006510b8 744b                     je 0x651105
006510ba 48837e1000               cmp qword ptr [rsi + 0x10], 0
006510bf 7444                     je 0x651105
006510c1 488b4610                 mov rax, qword ptr [rsi + 0x10]
006510c5 4c8d43f8                 lea r8, [rbx - 8]
006510c9 488d0c80                 lea rcx, [rax + rax*4]
006510cd 488b06                   mov rax, qword ptr [rsi]
006510d0 488d14c8                 lea rdx, [rax + rcx*8]
006510d4 488bc8                   mov rcx, rax
006510d7 e8d4340000               call 0x6545b0
006510dc 488b4e10                 mov rcx, qword ptr [rsi + 0x10]
006510e0 488d1489                 lea rdx, [rcx + rcx*4]
006510e4 488b0e                   mov rcx, qword ptr [rsi]
006510e7 488d14d1                 lea rdx, [rcx + rdx*8]
006510eb 483bc2                   cmp rax, rdx
006510ee 7415                     je 0x651105
006510f0 48ffc7                   inc rdi
006510f3 4883c328                 add rbx, 0x28
006510f7 493bfd                   cmp rdi, r13
006510fa 0f8540ffffff             jne 0x651040
00651100 bfffffffff               mov edi, 0xffffffff
00651105 4c8b742420               mov r14, qword ptr [rsp + 0x20]
0065110a 4c8b6c2428               mov r13, qword ptr [rsp + 0x28]
0065110f 488b742460               mov rsi, qword ptr [rsp + 0x60]
00651114 488b6c2458               mov rbp, qword ptr [rsp + 0x58]
00651119 488b5c2450               mov rbx, qword ptr [rsp + 0x50]
0065111e 41893c24                 mov dword ptr [r12], edi
00651122 f049ff8f00030000         lock dec qword ptr [r15 + 0x300]
0065112a 4180bf8e03000000         cmp byte ptr [r15 + 0x38e], 0
00651132 488b7c2430               mov rdi, qword ptr [rsp + 0x30]
00651137 750c                     jne 0x651145
00651139 418b1424                 mov edx, dword ptr [r12]
0065113d 498bcf                   mov rcx, r15
00651140 e8cbfaffff               call 0x650c10
00651145 41833c2400               cmp dword ptr [r12], 0
0065114a 7c15                     jl 0x651161
0065114c 418b0c24                 mov ecx, dword ptr [r12]
00651150 498b4708                 mov rax, qword ptr [r15 + 8]
00651154 488b04c8                 mov rax, qword ptr [rax + rcx*8]
00651158 4883c438                 add rsp, 0x38
0065115c 415f                     pop r15
0065115e 415c                     pop r12
00651160 c3                       ret
00651161 33c0                     xor eax, eax
00651163 4883c438                 add rsp, 0x38
00651167 415f                     pop r15
00651169 415c                     pop r12
0065116b c3                       ret
