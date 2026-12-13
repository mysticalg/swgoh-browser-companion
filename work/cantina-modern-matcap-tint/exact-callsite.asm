00651a0e e81dd7ffff               call 0x64f130
00651a13 84c0                     test al, al
00651a15 0f8437070000             je 0x652152
00651a1b 4885ff                   test rdi, rdi
00651a1e 741c                     je 0x651a3c
00651a20 4863867c030000           movsxd rax, dword ptr [rsi + 0x37c]
00651a27 48ffc0                   inc rax
00651a2a 488d0c80                 lea rcx, [rax + rax*4]
00651a2e 488d14cf                 lea rdx, [rdi + rcx*8]
00651a32 488d4c2468               lea rcx, [rsp + 0x68]
00651a37 e8940cfeff               call 0x6326d0
00651a3c 4c8d8570010000           lea r8, [rbp + 0x170]
00651a43 488bce                   mov rcx, rsi
00651a46 488d542468               lea rdx, [rsp + 0x68]
00651a4b e890f5ffff               call 0x650fe0
00651a50 4c8be0                   mov r12, rax
00651a53 418bc5                   mov eax, r13d
00651a56 4d85e4                   test r12, r12
00651a59 0f94c0                   sete al
00651a5c 418906                   mov dword ptr [r14], eax
00651a5f 4d85e4                   test r12, r12
