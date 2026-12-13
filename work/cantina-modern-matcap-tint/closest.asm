00650ea0 4c89442418               mov qword ptr [rsp + 0x18], r8
00650ea5 4889542410               mov qword ptr [rsp + 0x10], rdx
00650eaa 4154                     push r12
00650eac 4156                     push r14
00650eae 4883ec48                 sub rsp, 0x48
00650eb2 48895c2460               mov qword ptr [rsp + 0x60], rbx
00650eb7 4c8bf1                   mov r14, rcx
00650eba 48897c2430               mov qword ptr [rsp + 0x30], rdi
00650ebf 4881c100030000           add rcx, 0x300
00650ec6 4c896c2428               mov qword ptr [rsp + 0x28], r13
00650ecb 4d8be0                   mov r12, r8
00650ece 4c897c2420               mov qword ptr [rsp + 0x20], r15
00650ed3 e89804c700               call 0x12c1370
00650ed8 33db                     xor ebx, ebx
00650eda 498dbec0020000           lea rdi, [r14 + 0x2c0]
00650ee1 41bdffffffff             mov r13d, 0xffffffff
00650ee7 41bf00000080             mov r15d, 0x80000000
00650eed 49395e38                 cmp qword ptr [r14 + 0x38], rbx
00650ef1 0f8484000000             je 0x650f7b
00650ef7 4c8b642468               mov r12, qword ptr [rsp + 0x68]
00650efc 48896c2440               mov qword ptr [rsp + 0x40], rbp
00650f01 4889742438               mov qword ptr [rsp + 0x38], rsi
00650f06 498b7628                 mov rsi, qword ptr [r14 + 0x28]
00650f0a 660f1f440000             nop word ptr [rax + rax]
00650f10 488bd6                   mov rdx, rsi
00650f13 498bcc                   mov rcx, r12
00650f16 e8251dfeff               call 0x632c40
00650f1b 8be8                     mov ebp, eax
00650f1d 413bc7                   cmp eax, r15d
00650f20 7e3d                     jle 0x650f5f
00650f22 4885ff                   test rdi, rdi
00650f25 7432                     je 0x650f59
00650f27 48837f1000               cmp qword ptr [rdi + 0x10], 0
00650f2c 742b                     je 0x650f59
00650f2e 488b4f10                 mov rcx, qword ptr [rdi + 0x10]
00650f32 4c8bc6                   mov r8, rsi
00650f35 488d1489                 lea rdx, [rcx + rcx*4]
00650f39 488b0f                   mov rcx, qword ptr [rdi]
00650f3c 488d14d1                 lea rdx, [rcx + rdx*8]
00650f40 e86b360000               call 0x6545b0
00650f45 488b4f10                 mov rcx, qword ptr [rdi + 0x10]
00650f49 488d1489                 lea rdx, [rcx + rcx*4]
00650f4d 488b0f                   mov rcx, qword ptr [rdi]
00650f50 488d14d1                 lea rdx, [rcx + rdx*8]
00650f54 483bc2                   cmp rax, rdx
00650f57 7506                     jne 0x650f5f
00650f59 448beb                   mov r13d, ebx
00650f5c 448bfd                   mov r15d, ebp
00650f5f 48ffc3                   inc rbx
00650f62 4883c628                 add rsi, 0x28
00650f66 493b5e38                 cmp rbx, qword ptr [r14 + 0x38]
00650f6a 75a4                     jne 0x650f10
00650f6c 488b742438               mov rsi, qword ptr [rsp + 0x38]
00650f71 488b6c2440               mov rbp, qword ptr [rsp + 0x40]
00650f76 4c8b642470               mov r12, qword ptr [rsp + 0x70]
00650f7b 4c8b7c2420               mov r15, qword ptr [rsp + 0x20]
00650f80 488b7c2430               mov rdi, qword ptr [rsp + 0x30]
00650f85 488b5c2460               mov rbx, qword ptr [rsp + 0x60]
00650f8a 45892c24                 mov dword ptr [r12], r13d
00650f8e f049ff8e00030000         lock dec qword ptr [r14 + 0x300]
00650f96 4180be8e03000000         cmp byte ptr [r14 + 0x38e], 0
00650f9e 4c8b6c2428               mov r13, qword ptr [rsp + 0x28]
00650fa3 750c                     jne 0x650fb1
00650fa5 418b1424                 mov edx, dword ptr [r12]
00650fa9 498bce                   mov rcx, r14
00650fac e85ffcffff               call 0x650c10
00650fb1 41833c2400               cmp dword ptr [r12], 0
00650fb6 7c15                     jl 0x650fcd
00650fb8 418b0c24                 mov ecx, dword ptr [r12]
00650fbc 498b4608                 mov rax, qword ptr [r14 + 8]
00650fc0 488b04c8                 mov rax, qword ptr [rax + rcx*8]
00650fc4 4883c448                 add rsp, 0x48
00650fc8 415e                     pop r14
00650fca 415c                     pop r12
00650fcc c3                       ret
00650fcd 33c0                     xor eax, eax
00650fcf 4883c448                 add rsp, 0x48
00650fd3 415e                     pop r14
00650fd5 415c                     pop r12
00650fd7 c3                       ret
