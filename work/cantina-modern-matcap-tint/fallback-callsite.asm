00652152 4c8d8570010000           lea r8, [rbp + 0x170]
00652159 488bce                   mov rcx, rsi
0065215c 488d542468               lea rdx, [rsp + 0x68]
00652161 e83aedffff               call 0x650ea0
00652166 4c8be0                   mov r12, rax
00652169 b802000000               mov eax, 2
0065216e 4d85e4                   test r12, r12
00652171 410f45c5                 cmovne eax, r13d
00652175 418906                   mov dword ptr [r14], eax
00652178 0f84e0feffff             je 0x65205e
