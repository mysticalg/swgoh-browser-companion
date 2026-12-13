00632040 4053                     push rbx
00632042 4883ec50                 sub rsp, 0x50
00632046 4c8bc2                   mov r8, rdx
00632049 488bd9                   mov rbx, rcx
0063204c 48395120                 cmp qword ptr [rcx + 0x20], rdx
00632050 0f84a8020000             je 0x6322fe
00632056 f643203f                 test byte ptr [rbx + 0x20], 0x3f
0063205a 488b4920                 mov rcx, qword ptr [rcx + 0x20]
0063205e 48896c2460               mov qword ptr [rsp + 0x60], rbp
00632063 488bc1                   mov rax, rcx
00632066 4889742468               mov qword ptr [rsp + 0x68], rsi
0063206b be00000000               mov esi, 0
00632070 48897c2470               mov qword ptr [rsp + 0x70], rdi
00632075 8bee                     mov ebp, esi
00632077 400f95c5                 setne bpl
0063207b 4c897c2440               mov qword ptr [rsp + 0x40], r15
00632080 48c1e806                 shr rax, 6
00632084 8bfe                     mov edi, esi
00632086 4803e8                   add rbp, rax
00632089 48895320                 mov qword ptr [rbx + 0x20], rdx
0063208d 4c8bfa                   mov r15, rdx
00632090 488bc2                   mov rax, rdx
00632093 4183e73f                 and r15d, 0x3f
00632097 400f95c7                 setne dil
0063209b 48c1e806                 shr rax, 6
0063209f 4803f8                   add rdi, rax
006320a2 483bef                   cmp rbp, rdi
006320a5 7548                     jne 0x6320ef
006320a7 483bca                   cmp rcx, rdx
006320aa 0f863a020000             jbe 0x6322ea
006320b0 4d85ff                   test r15, r15
006320b3 0f8431020000             je 0x6322ea
006320b9 418bcf                   mov ecx, r15d
006320bc ba01000000               mov edx, 1
006320c1 48d3e2                   shl rdx, cl
006320c4 48ffca                   dec rdx
006320c7 4981f880000000           cmp r8, 0x80
006320ce 7709                     ja 0x6320d9
006320d0 482114eb                 and qword ptr [rbx + rbp*8], rdx
006320d4 e911020000               jmp 0x6322ea
006320d9 488b4308                 mov rax, qword ptr [rbx + 8]
006320dd 488b4ce8f8               mov rcx, qword ptr [rax + rbp*8 - 8]
006320e2 4823ca                   and rcx, rdx
006320e5 48894ce8f8               mov qword ptr [rax + rbp*8 - 8], rcx
006320ea e9fb010000               jmp 0x6322ea
006320ef 4c89642478               mov qword ptr [rsp + 0x78], r12
006320f4 4883ff02                 cmp rdi, 2
006320f8 0f87cc000000             ja 0x6321ca
006320fe 483bef                   cmp rbp, rdi
00632101 0f86de010000             jbe 0x6322e5
00632107 4883fd02                 cmp rbp, 2
0063210b 771e                     ja 0x63212b
0063210d 482bef                   sub rbp, rdi
00632110 488d4b08                 lea rcx, [rbx + 8]
00632114 48c1e503                 shl rbp, 3
00632118 488d0cf9                 lea rcx, [rcx + rdi*8]
0063211c 4c8bc5                   mov r8, rbp
0063211f 33d2                     xor edx, edx
00632121 e87aaa6101               call 0x1c4cba0
00632126 e97f000000               jmp 0x6321aa
0063212b 488b7308                 mov rsi, qword ptr [rbx + 8]
0063212f 4885ff                   test rdi, rdi
00632132 741e                     je 0x632152
00632134 4c8bc3                   mov r8, rbx
00632137 488bce                   mov rcx, rsi
0063213a 4c2bc6                   sub r8, rsi
0063213d 488bd7                   mov rdx, rdi
00632140 488b01                   mov rax, qword ptr [rcx]
00632143 4989440808               mov qword ptr [r8 + rcx + 8], rax
00632148 488d4908                 lea rcx, [rcx + 8]
0063214c 4883ea01                 sub rdx, 1
00632150 75ee                     jne 0x632140
00632152 4883ff02                 cmp rdi, 2
00632156 731c                     jae 0x632174
00632158 41b802000000             mov r8d, 2
0063215e 488d4b08                 lea rcx, [rbx + 8]
00632162 4c2bc7                   sub r8, rdi
00632165 488d0cf9                 lea rcx, [rcx + rdi*8]
00632169 49c1e003                 shl r8, 3
0063216d 33d2                     xor edx, edx
0063216f e82caa6101               call 0x1c4cba0
00632174 488b2ded40c501           mov rbp, qword ptr [rip + 0x1c540ed]
0063217b 4c8d0d3e217001           lea r9, [rip + 0x170213e]
00632182 440fb703                 movzx r8d, word ptr [rbx]
00632186 488bcd                   mov rcx, rbp
00632189 488bd6                   mov rdx, rsi
0063218c c74424201b010000         mov dword ptr [rsp + 0x20], 0x11b
00632194 e83756c800               call 0x12b77d0
00632199 84c0                     test al, al
0063219b 750d                     jne 0x6321aa
0063219d 384505                   cmp byte ptr [rbp + 5], al
006321a0 7408                     je 0x6321aa
006321a2 488bce                   mov rcx, rsi
006321a5 e8ce885f01               call 0x1c2aa78
006321aa 4d85ff                   test r15, r15
006321ad 0f8432010000             je 0x6322e5
006321b3 498bcf                   mov rcx, r15
006321b6 ba01000000               mov edx, 1
006321bb 48d3e2                   shl rdx, cl
006321be 48ffca                   dec rdx
006321c1 482114fb                 and qword ptr [rbx + rdi*8], rdx
006321c5 e91b010000               jmp 0x6322e5
006321ca 440fb70b                 movzx r9d, word ptr [rbx]
006321ce 4c8d25eb207001           lea r12, [rip + 0x17020eb]
006321d5 488b0d8c40c501           mov rcx, qword ptr [rip + 0x1c5408c]
006321dc 488d14fd00000000         lea rdx, [rdi*8]
006321e4 c744243025010000         mov dword ptr [rsp + 0x30], 0x125
006321ec 41b810000000             mov r8d, 0x10
006321f2 4c89642428               mov qword ptr [rsp + 0x28], r12
006321f7 89742420                 mov dword ptr [rsp + 0x20], esi
006321fb 4c89742448               mov qword ptr [rsp + 0x48], r14
00632200 e8db4ec800               call 0x12b70e0
00632205 4c8bf0                   mov r14, rax
00632208 4883fd02                 cmp rbp, 2
0063220c 7742                     ja 0x632250
0063220e 4885ed                   test rbp, rbp
00632211 741f                     je 0x632232
00632213 4c8bc3                   mov r8, rbx
00632216 488bd0                   mov rdx, rax
00632219 4c2bc0                   sub r8, rax
0063221c 488bcd                   mov rcx, rbp
0063221f 90                       nop
00632220 498b441008               mov rax, qword ptr [r8 + rdx + 8]
00632225 488902                   mov qword ptr [rdx], rax
00632228 488d5208                 lea rdx, [rdx + 8]
0063222c 4883e901                 sub rcx, 1
00632230 75ee                     jne 0x632220
00632232 482bfd                   sub rdi, rbp
00632235 498d0cee                 lea rcx, [r14 + rbp*8]
00632239 48c1e703                 shl rdi, 3
0063223d 33d2                     xor edx, edx
0063223f 4c8bc7                   mov r8, rdi
00632242 e859a96101               call 0x1c4cba0
00632247 48897310                 mov qword ptr [rbx + 0x10], rsi
0063224b e98c000000               jmp 0x6322dc
00632250 483bef                   cmp rbp, rdi
00632253 488bd7                   mov rdx, rdi
00632256 480f42d5                 cmovb rdx, rbp
0063225a 4885d2                   test rdx, rdx
0063225d 7415                     je 0x632274
0063225f 90                       nop
00632260 488b4308                 mov rax, qword ptr [rbx + 8]
00632264 488b0cf0                 mov rcx, qword ptr [rax + rsi*8]
00632268 49890cf6                 mov qword ptr [r14 + rsi*8], rcx
0063226c 48ffc6                   inc rsi
0063226f 483bf2                   cmp rsi, rdx
00632272 72ec                     jb 0x632260
00632274 483bd7                   cmp rdx, rdi
00632277 7315                     jae 0x63228e
00632279 498d0cd6                 lea rcx, [r14 + rdx*8]
0063227d 4c8bc7                   mov r8, rdi
00632280 4c2bc2                   sub r8, rdx
00632283 33d2                     xor edx, edx
00632285 49c1e003                 shl r8, 3
00632289 e812a96101               call 0x1c4cba0
0063228e 488b6b08                 mov rbp, qword ptr [rbx + 8]
00632292 4d8bcc                   mov r9, r12
00632295 488b35cc3fc501           mov rsi, qword ptr [rip + 0x1c53fcc]
0063229c 488bd5                   mov rdx, rbp
0063229f 440fb703                 movzx r8d, word ptr [rbx]
006322a3 488bce                   mov rcx, rsi
006322a6 c744242036010000         mov dword ptr [rsp + 0x20], 0x136
006322ae e81d55c800               call 0x12b77d0
006322b3 84c0                     test al, al
006322b5 750d                     jne 0x6322c4
006322b7 384605                   cmp byte ptr [rsi + 5], al
006322ba 7408                     je 0x6322c4
006322bc 488bcd                   mov rcx, rbp
006322bf e8b4875f01               call 0x1c2aa78
006322c4 4d85ff                   test r15, r15
006322c7 7413                     je 0x6322dc
006322c9 498bcf                   mov rcx, r15
006322cc ba01000000               mov edx, 1
006322d1 48d3e2                   shl rdx, cl
006322d4 48ffca                   dec rdx
006322d7 492154fef8               and qword ptr [r14 + rdi*8 - 8], rdx
006322dc 4c897308                 mov qword ptr [rbx + 8], r14
006322e0 4c8b742448               mov r14, qword ptr [rsp + 0x48]
006322e5 4c8b642478               mov r12, qword ptr [rsp + 0x78]
006322ea 488b7c2470               mov rdi, qword ptr [rsp + 0x70]
006322ef 488b742468               mov rsi, qword ptr [rsp + 0x68]
006322f4 488b6c2460               mov rbp, qword ptr [rsp + 0x60]
006322f9 4c8b7c2440               mov r15, qword ptr [rsp + 0x40]
006322fe 4883c450                 add rsp, 0x50
00632302 5b                       pop rbx
00632303 c3                       ret
00632304 cc                       int3
00632305 cc                       int3
00632306 cc                       int3
00632307 cc                       int3
00632308 cc                       int3
00632309 cc                       int3
0063230a cc                       int3
0063230b cc                       int3
0063230c cc                       int3
0063230d cc                       int3
0063230e cc                       int3
0063230f cc                       int3
