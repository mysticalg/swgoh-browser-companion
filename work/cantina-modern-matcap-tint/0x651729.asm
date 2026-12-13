00651729 4c89bc2410020000         mov qword ptr [rsp + 0x210], r15
00651731 4885ff                   test rdi, rdi
00651734 7412                     je 0x651748
00651736 48399f00060000           cmp qword ptr [rdi + 0x600], rbx
0065173d 7409                     je 0x651748
0065173f 4c8bbf00060000           mov r15, qword ptr [rdi + 0x600]
00651746 eb03                     jmp 0x65174b
00651748 4d8bfe                   mov r15, r14
0065174b 8b85b8010000             mov eax, dword ptr [rbp + 0x1b8]
00651751 488d4c2468               lea rcx, [rsp + 0x68]
00651756 488b9580010000           mov rdx, qword ptr [rbp + 0x180]
0065175d 4c8bcf                   mov r9, rdi
00651760 89442428                 mov dword ptr [rsp + 0x28], eax
00651764 4d8bc6                   mov r8, r14
00651767 8b85b0010000             mov eax, dword ptr [rbp + 0x1b0]
0065176d 89442420                 mov dword ptr [rsp + 0x20], eax
00651771 4c89ac2460020000         mov qword ptr [rsp + 0x260], r13
00651779 e862b2ffff               call 0x64c9e0
0065177e 498d9790030000           lea rdx, [r15 + 0x390]
00651785 488d4c2468               lea rcx, [rsp + 0x68]
0065178a e801391000               call 0x755090
0065178f 84c0                     test al, al
00651791 744e                     je 0x6517e1
00651793 488b052669b101           mov rax, qword ptr [rip + 0x1b16926]
0065179a 8b8e7c030000             mov ecx, dword ptr [rsi + 0x37c]
006517a0 4c8b5010                 mov r10, qword ptr [rax + 0x10]
006517a4 4d85d2                   test r10, r10
006517a7 7438                     je 0x6517e1
006517a9 458bcc                   mov r9d, r12d
006517ac 488bd3                   mov rdx, rbx
006517af 41d3e1                   shl r9d, cl
006517b2 4c8bc3                   mov r8, rbx
006517b5 6666660f1f840000000000   nop word ptr [rax + rax]
006517c0 488b05f968b101           mov rax, qword ptr [rip + 0x1b168f9]
006517c7 488b08                   mov rcx, qword ptr [rax]
006517ca 46854c0114               test dword ptr [rcx + r8 + 0x14], r9d
006517cf 0f851c010000             jne 0x6518f1
006517d5 48ffc2                   inc rdx
006517d8 4983c018                 add r8, 0x18
006517dc 493bd2                   cmp rdx, r10
006517df 75df                     jne 0x6517c0
006517e1 4532ed                   xor r13b, r13b
006517e4 440fb7442468             movzx r8d, word ptr [rsp + 0x68]
006517ea 488d542468               lea rdx, [rsp + 0x68]
006517ef b819000000               mov eax, 0x19
006517f4 48895dd0                 mov qword ptr [rbp - 0x30], rbx
006517f8 0f57c0                   xorps xmm0, xmm0
006517fb 668945c8                 mov word ptr [rbp - 0x38], ax
006517ff 488d4dc8                 lea rcx, [rbp - 0x38]
00651803 48895dd8                 mov qword ptr [rbp - 0x28], rbx
00651807 f30f7f45e0               movdqu xmmword ptr [rbp - 0x20], xmm0
0065180c e8ef12feff               call 0x632b00
00651811 4c8b4588                 mov r8, qword ptr [rbp - 0x78]
00651815 488d4c2470               lea rcx, [rsp + 0x70]
0065181a 41f6c03f                 test r8b, 0x3f
0065181e 498bc0                   mov rax, r8
00651821 488bd3                   mov rdx, rbx
00651824 0f95c2                   setne dl
00651827 48c1e806                 shr rax, 6
0065182b 4803d0                   add rdx, rax
0065182e 48c1e203                 shl rdx, 3
00651832 4981f880000000           cmp r8, 0x80
00651839 41b84b15378f             mov r8d, 0x8f37154b
0065183f 480f474c2470             cmova rcx, qword ptr [rsp + 0x70]
00651845 e8467ff700               call 0x15c9790
0065184a 488d8e80020000           lea rcx, [rsi + 0x280]
00651851 8945f0                   mov dword ptr [rbp - 0x10], eax
00651854 4c8be3                   mov r12, rbx
00651857 e814fbc600               call 0x12c1370
0065185c 488b8e30020000           mov rcx, qword ptr [rsi + 0x230]
00651863 483b8ea0010000           cmp rcx, qword ptr [rsi + 0x1a0]
0065186a 0f858a000000             jne 0x6518fa
00651870 4c6b9e2802000038         imul r11, qword ptr [rsi + 0x228], 0x38
00651878 4c6b962802000038         imul r10, qword ptr [rsi + 0x228], 0x38
00651880 4c039e20020000           add r11, qword ptr [rsi + 0x220]
00651887 4c039620020000           add r10, qword ptr [rsi + 0x220]
0065188e 4d3bd3                   cmp r10, r11
00651891 0f84fe000000             je 0x651995
00651897 660f1f840000000000       nop word ptr [rax + rax]
006518a0 498bd2                   mov rdx, r10
006518a3 488d8ee8010000           lea rcx, [rsi + 0x1e8]
006518aa e82107feff               call 0x631fd0
006518af 84c0                     test al, al
006518b1 7530                     jne 0x6518e3
006518b3 389ea8010000             cmp byte ptr [rsi + 0x1a8], bl
006518b9 0f84d6000000             je 0x651995
006518bf 48399ea0010000           cmp qword ptr [rsi + 0x1a0], rbx
006518c6 0f86c9000000             jbe 0x651995
006518cc 488d8eb0010000           lea rcx, [rsi + 0x1b0]
006518d3 498bd2                   mov rdx, r10
006518d6 e8f506feff               call 0x631fd0
006518db 84c0                     test al, al
006518dd 0f84b2000000             je 0x651995
006518e3 4983c238                 add r10, 0x38
006518e7 4d3bd3                   cmp r10, r11
006518ea 75b4                     jne 0x6518a0
006518ec e9a4000000               jmp 0x651995
006518f1 450fb6ec                 movzx r13d, r12b
006518f5 e9eafeffff               jmp 0x6517e4
006518fa 4c8d45c8                 lea r8, [rbp - 0x38]
006518fe 488d542440               lea rdx, [rsp + 0x40]
00651903 488d8e98010000           lea rcx, [rsi + 0x198]
0065190a e831270000               call 0x654040
0065190f 488b442440               mov rax, qword ptr [rsp + 0x40]
00651914 4883f8ff                 cmp rax, -1
00651918 7570                     jne 0x65198a
0065191a 4c6b9e2802000038         imul r11, qword ptr [rsi + 0x228], 0x38
00651922 4c6b962802000038         imul r10, qword ptr [rsi + 0x228], 0x38
0065192a 4c039e20020000           add r11, qword ptr [rsi + 0x220]
00651931 4c039620020000           add r10, qword ptr [rsi + 0x220]
00651938 4d3bd3                   cmp r10, r11
0065193b 7458                     je 0x651995
0065193d 0f1f00                   nop dword ptr [rax]
00651940 498bd2                   mov rdx, r10
00651943 488d8ee8010000           lea rcx, [rsi + 0x1e8]
0065194a e88106feff               call 0x631fd0
0065194f 84c0                     test al, al
00651951 7524                     jne 0x651977
00651953 389ea8010000             cmp byte ptr [rsi + 0x1a8], bl
00651959 743a                     je 0x651995
0065195b 48399ea0010000           cmp qword ptr [rsi + 0x1a0], rbx
00651962 7631                     jbe 0x651995
00651964 488d8eb0010000           lea rcx, [rsi + 0x1b0]
0065196b 498bd2                   mov rdx, r10
0065196e e85d06feff               call 0x631fd0
00651973 84c0                     test al, al
00651975 741e                     je 0x651995
00651977 4983c238                 add r10, 0x38
0065197b 4d3bd3                   cmp r10, r11
0065197e 75c0                     jne 0x651940
00651980 f048ff8e80020000         lock dec qword ptr [rsi + 0x280]
00651988 eb63                     jmp 0x6519ed
0065198a 4c6bd038                 imul r10, rax, 0x38
0065198e 4c039620020000           add r10, qword ptr [rsi + 0x220]
00651995 486b862802000038         imul rax, qword ptr [rsi + 0x228], 0x38
0065199d 48038620020000           add rax, qword ptr [rsi + 0x220]
006519a4 4c3bd0                   cmp r10, rax
006519a7 7404                     je 0x6519ad
006519a9 4d8b6230                 mov r12, qword ptr [r10 + 0x30]
006519ad f048ff8e80020000         lock dec qword ptr [rsi + 0x280]
006519b5 4d85e4                   test r12, r12
006519b8 7433                     je 0x6519ed
006519ba 4584ed                   test r13b, r13b
006519bd 0f841a080000             je 0x6521dd
006519c3 496344244c               movsxd rax, dword ptr [r12 + 0x4c]
006519c8 498d9790030000           lea rdx, [r15 + 0x390]
006519cf 4d8b442440               mov r8, qword ptr [r12 + 0x40]
006519d4 488d0c80                 lea rcx, [rax + rax*4]
006519d8 498b4028                 mov rax, qword ptr [r8 + 0x28]
006519dc 488d0cc8                 lea rcx, [rax + rcx*8]
006519e0 e8ab361000               call 0x755090
006519e5 84c0                     test al, al
006519e7 0f85f0070000             jne 0x6521dd
006519ed 4c8bb598010000           mov r14, qword ptr [rbp + 0x198]
006519f4 4533ed                   xor r13d, r13d
006519f7 458be5                   mov r12d, r13d
006519fa 41833e02                 cmp dword ptr [r14], 2
006519fe 0f84dd060000             je 0x6520e1
00651a04 c78570010000ffffffff     mov dword ptr [rbp + 0x170], 0xffffffff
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
00651a62 0f8516070000             jne 0x65217e
00651a68 8b0d66aeb701             mov ecx, dword ptr [rip + 0x1b7ae66]
00651a6e 488d1d8be59aff           lea rbx, [rip - 0x651a75]
00651a75 65488b042558000000       mov rax, qword ptr gs:[0x58]
00651a7e ba1c000000               mov edx, 0x1c
00651a83 488b04c8                 mov rax, qword ptr [rax + rcx*8]
00651a87 8b0402                   mov eax, dword ptr [rdx + rax]
00651a8a 39058468c801             cmp dword ptr [rip + 0x1c86884], eax
00651a90 0f8fde070000             jg 0x652274
00651a96 ba01000000               mov edx, 1
00651a9b 44886c2440               mov byte ptr [rsp + 0x40], r13b
00651aa0 6689542460               mov word ptr [rsp + 0x60], dx
00651aa5 498d8f90030000           lea rcx, [r15 + 0x390]
00651aac 488d542468               lea rdx, [rsp + 0x68]
00651ab1 c644245f1f               mov byte ptr [rsp + 0x5f], 0x1f
00651ab6 4c8d4c2440               lea r9, [rsp + 0x40]
00651abb e8e051feff               call 0x636ca0
00651ac0 480fbe54245f             movsx rdx, byte ptr [rsp + 0x5f]
00651ac6 f6c2c0                   test dl, 0xc0
00651ac9 750a                     jne 0x651ad5
00651acb b91f000000               mov ecx, 0x1f
00651ad0 482bca                   sub rcx, rdx
00651ad3 eb05                     jmp 0x651ada
00651ad5 488b4c2450               mov rcx, qword ptr [rsp + 0x50]
00651ada 4885c9                   test rcx, rcx
00651add 751d                     jne 0x651afc
00651adf 4c8b0562e3b001           mov r8, qword ptr [rip + 0x1b0e362]
00651ae6 488d4c2440               lea rcx, [rsp + 0x40]
00651aeb 488b154ee3b001           mov rdx, qword ptr [rip + 0x1b0e34e]
00651af2 e83991acff               call 0x11ac30
00651af7 0fb654245f               movzx edx, byte ptr [rsp + 0x5f]
00651afc 48638680030000           movsxd rax, dword ptr [rsi + 0x380]
00651b03 488dbbd0f81502           lea rdi, [rbx + 0x215f8d0]
00651b0a 4c8bad58010000           mov r13, qword ptr [rbp + 0x158]
00651b11 488d0c80                 lea rcx, [rax + rax*4]
00651b15 488d3ccf                 lea rdi, [rdi + rcx*8]
00651b19 4d3bef                   cmp r13, r15
00651b1c 0f8510010000             jne 0x651c32
00651b22 f6c2c0                   test dl, 0xc0
00651b25 488d5c2440               lea rbx, [rsp + 0x40]
00651b2a 480f455c2440             cmovne rbx, qword ptr [rsp + 0x40]
00651b30 807f1f40                 cmp byte ptr [rdi + 0x1f], 0x40
00651b34 7203                     jb 0x651b39
00651b36 488b3f                   mov rdi, qword ptr [rdi]
00651b39 498b4500                 mov rax, qword ptr [r13]
00651b3d 498bcd                   mov rcx, r13
00651b40 ff5048                   call qword ptr [rax + 0x48]
00651b43 8b8db8010000             mov ecx, dword ptr [rbp + 0x1b8]
00651b49 488d15f0827a01           lea rdx, [rip + 0x17a82f0]
00651b50 448b8db0010000           mov r9d, dword ptr [rbp + 0x1b0]
00651b57 4c8bc0                   mov r8, rax
00651b5a 48895c2430               mov qword ptr [rsp + 0x30], rbx
00651b5f 48897c2428               mov qword ptr [rsp + 0x28], rdi
00651b64 894c2420                 mov dword ptr [rsp + 0x20], ecx
00651b68 488d4df8                 lea rcx, [rbp - 8]
00651b6c e86f38c700               call 0x12c53e0
00651b71 4c8d3d48276e01           lea r15, [rip + 0x16e2748]
00651b78 c6457801                 mov byte ptr [rbp + 0x78], 1
00651b7c 4533ed                   xor r13d, r13d
00651b7f 4c897d38                 mov qword ptr [rbp + 0x38], r15
00651b83 4c897d40                 mov qword ptr [rbp + 0x40], r15
00651b87 80781f40                 cmp byte ptr [rax + 0x1f], 0x40
00651b8b 4c897d48                 mov qword ptr [rbp + 0x48], r15
00651b8f 4c89ad80000000           mov qword ptr [rbp + 0x80], r13
00651b96 4489ad88000000           mov dword ptr [rbp + 0x88], r13d
00651b9d 4c89bd90000000           mov qword ptr [rbp + 0x90], r15
00651ba4 4c89bd98000000           mov qword ptr [rbp + 0x98], r15
00651bab 7203                     jb 0x651bb0
00651bad 488b00                   mov rax, qword ptr [rax]
00651bb0 488d4d30                 lea rcx, [rbp + 0x30]
00651bb4 48894530                 mov qword ptr [rbp + 0x30], rax
00651bb8 4c897d50                 mov qword ptr [rbp + 0x50], r15
00651bbc c7455854040000           mov dword ptr [rbp + 0x58], 0x454
00651bc3 c7455cffffffff           mov dword ptr [rbp + 0x5c], 0xffffffff
00651bca 48c7456001000000         mov qword ptr [rbp + 0x60], 1
00651bd2 44896d68                 mov dword ptr [rbp + 0x68], r13d
00651bd6 4c896d70                 mov qword ptr [rbp + 0x70], r13
00651bda e8f131d200               call 0x1374dd0
00651bdf 0fb64517                 movzx eax, byte ptr [rbp + 0x17]
00651be3 24c0                     and al, 0xc0
00651be5 3c40                     cmp al, 0x40
00651be7 0f8581010000             jne 0x651d6e
00651bed 488b7df8                 mov rdi, qword ptr [rbp - 8]
00651bf1 4d8bcf                   mov r9, r15
00651bf4 488b1d6d46c301           mov rbx, qword ptr [rip + 0x1c3466d]
00651bfb 488bd7                   mov rdx, rdi
00651bfe 440fb74518               movzx r8d, word ptr [rbp + 0x18]
00651c03 488bcb                   mov rcx, rbx
00651c06 c744242018020000         mov dword ptr [rsp + 0x20], 0x218
00651c0e e8bd5bc600               call 0x12b77d0
00651c13 84c0                     test al, al
00651c15 0f8553010000             jne 0x651d6e
00651c1b 44386b05                 cmp byte ptr [rbx + 5], r13b
00651c1f 0f8449010000             je 0x651d6e
00651c25 488bcf                   mov rcx, rdi
00651c28 e84b8e5d01               call 0x1c2aa78
00651c2d e93c010000               jmp 0x651d6e
00651c32 f6c2c0                   test dl, 0xc0
00651c35 4c8d742440               lea r14, [rsp + 0x40]
00651c3a 4c0f45742440             cmovne r14, qword ptr [rsp + 0x40]
00651c40 807f1f40                 cmp byte ptr [rdi + 0x1f], 0x40
00651c44 7203                     jb 0x651c49
00651c46 488b3f                   mov rdi, qword ptr [rdi]
00651c49 498b07                   mov rax, qword ptr [r15]
00651c4c 498bcf                   mov rcx, r15
00651c4f ff5048                   call qword ptr [rax + 0x48]
00651c52 498b5500                 mov rdx, qword ptr [r13]
00651c56 498bcd                   mov rcx, r13
00651c59 488bd8                   mov rbx, rax
00651c5c ff5248                   call qword ptr [rdx + 0x48]
00651c5f 8b8db8010000             mov ecx, dword ptr [rbp + 0x1b8]
00651c65 488d1554817a01           lea rdx, [rip + 0x17a8154]
00651c6c 4c89742438               mov qword ptr [rsp + 0x38], r14
00651c71 4c8bcb                   mov r9, rbx
00651c74 48897c2430               mov qword ptr [rsp + 0x30], rdi
00651c79 4c8bc0                   mov r8, rax
00651c7c 894c2428                 mov dword ptr [rsp + 0x28], ecx
00651c80 8b8db0010000             mov ecx, dword ptr [rbp + 0x1b0]
00651c86 894c2420                 mov dword ptr [rsp + 0x20], ecx
00651c8a 488d4d90                 lea rcx, [rbp - 0x70]
00651c8e e84d37c700               call 0x12c53e0
00651c93 4c8d3d26266e01           lea r15, [rip + 0x16e2626]
00651c9a c685e800000001           mov byte ptr [rbp + 0xe8], 1
00651ca1 4533ed                   xor r13d, r13d
00651ca4 4c89bda8000000           mov qword ptr [rbp + 0xa8], r15
00651cab 4c89bdb0000000           mov qword ptr [rbp + 0xb0], r15
00651cb2 80781f40                 cmp byte ptr [rax + 0x1f], 0x40
00651cb6 4c89bdb8000000           mov qword ptr [rbp + 0xb8], r15
00651cbd 4c89adf0000000           mov qword ptr [rbp + 0xf0], r13
00651cc4 4489adf8000000           mov dword ptr [rbp + 0xf8], r13d
00651ccb 4c89bd00010000           mov qword ptr [rbp + 0x100], r15
00651cd2 4c89bd08010000           mov qword ptr [rbp + 0x108], r15
00651cd9 7203                     jb 0x651cde
00651cdb 488b00                   mov rax, qword ptr [rax]
00651cde 488d8da0000000           lea rcx, [rbp + 0xa0]
00651ce5 488985a0000000           mov qword ptr [rbp + 0xa0], rax
00651cec 4c89bdc0000000           mov qword ptr [rbp + 0xc0], r15
00651cf3 c785c800000058040000     mov dword ptr [rbp + 0xc8], 0x458
00651cfd c785cc000000ffffffff     mov dword ptr [rbp + 0xcc], 0xffffffff
00651d07 48c785d000000001000000   mov qword ptr [rbp + 0xd0], 1
00651d12 4489add8000000           mov dword ptr [rbp + 0xd8], r13d
00651d19 4c89ade0000000           mov qword ptr [rbp + 0xe0], r13
00651d20 e8ab30d200               call 0x1374dd0
00651d25 0fb645af                 movzx eax, byte ptr [rbp - 0x51]
00651d29 24c0                     and al, 0xc0
00651d2b 3c40                     cmp al, 0x40
00651d2d 7538                     jne 0x651d67
00651d2f 488b7d90                 mov rdi, qword ptr [rbp - 0x70]
00651d33 4d8bcf                   mov r9, r15
00651d36 488b1d2b45c301           mov rbx, qword ptr [rip + 0x1c3452b]
00651d3d 488bd7                   mov rdx, rdi
00651d40 440fb745b0               movzx r8d, word ptr [rbp - 0x50]
00651d45 488bcb                   mov rcx, rbx
00651d48 c744242018020000         mov dword ptr [rsp + 0x20], 0x218
00651d50 e87b5ac600               call 0x12b77d0
00651d55 84c0                     test al, al
00651d57 750e                     jne 0x651d67
00651d59 44386b05                 cmp byte ptr [rbx + 5], r13b
00651d5d 7408                     je 0x651d67
00651d5f 488bcf                   mov rcx, rdi
00651d62 e8118d5d01               call 0x1c2aa78
00651d67 4c8bb598010000           mov r14, qword ptr [rbp + 0x198]
00651d6e 0fb644245f               movzx eax, byte ptr [rsp + 0x5f]
00651d73 24c0                     and al, 0xc0
00651d75 3c40                     cmp al, 0x40
00651d77 0f85e1020000             jne 0x65205e
00651d7d 4c8b742440               mov r14, qword ptr [rsp + 0x40]
00651d82 0fb75c2460               movzx ebx, word ptr [rsp + 0x60]
00651d87 4c8b3dda44c301           mov r15, qword ptr [rip + 0x1c344da]
00651d8e 4d85f6                   test r14, r14
00651d91 0f84c0020000             je 0x652057
00651d97 41807f0500               cmp byte ptr [r15 + 5], 0
00651d9c 753a                     jne 0x651dd8
00651d9e 498bd6                   mov rdx, r14
00651da1 498bcf                   mov rcx, r15
00651da4 e8075dc600               call 0x12b7ab0
00651da9 4885c0                   test rax, rax
00651dac 7412                     je 0x651dc0
00651dae 4c8b00                   mov r8, qword ptr [rax]
00651db1 498bd6                   mov rdx, r14
00651db4 488bc8                   mov rcx, rax
00651db7 41ff5018                 call qword ptr [r8 + 0x18]
00651dbb e997020000               jmp 0x652057
00651dc0 41807f0500               cmp byte ptr [r15 + 5], 0
00651dc5 0f848c020000             je 0x652057
00651dcb 498bce                   mov rcx, r14
00651dce e8a58c5d01               call 0x1c2aa78
00651dd3 e97f020000               jmp 0x652057
00651dd8 83fb08                   cmp ebx, 8
00651ddb 0f83a8010000             jae 0x651f89
00651de1 49837f1000               cmp qword ptr [r15 + 0x10], 0
00651de6 0f84b8000000             je 0x651ea4
00651dec 83fb01                   cmp ebx, 1
00651def 0f85af000000             jne 0x651ea4
00651df5 488b0de42db301           mov rcx, qword ptr [rip + 0x1b32de4]
00651dfc 4883f9ff                 cmp rcx, -1
00651e00 0f849a000000             je 0x651ea0
00651e06 ff15cc8a6101             call qword ptr [rip + 0x1618acc]
00651e0c 488bf8                   mov rdi, rax
00651e0f 4885c0                   test rax, rax
00651e12 0f8488000000             je 0x651ea0
00651e18 4c3b7050                 cmp r14, qword ptr [rax + 0x50]
00651e1c 754d                     jne 0x651e6b
00651e1e 498b56f0                 mov rdx, qword ptr [r14 - 0x10]
00651e22 4885d2                   test rdx, rdx
00651e25 740a                     je 0x651e31
00651e27 4c8b00                   mov r8, qword ptr [rax]
00651e2a 488bc8                   mov rcx, rax
00651e2d 41ff5030                 call qword ptr [r8 + 0x30]
00651e31 418b46f8                 mov eax, dword ptr [r14 - 8]
00651e35 48d1e8                   shr rax, 1
00651e38 48298798000000           sub qword ptr [rdi + 0x98], rax
00651e3f 41834ef801               or dword ptr [r14 - 8], 1
00651e44 0f1f4000                 nop dword ptr [rax]
00651e48 0f1f840000000000         nop dword ptr [rax + rax]
00651e50 488b4750                 mov rax, qword ptr [rdi + 0x50]
00651e54 488b48f0                 mov rcx, qword ptr [rax - 0x10]
00651e58 48894f50                 mov qword ptr [rdi + 0x50], rcx
00651e5c 4885c9                   test rcx, rcx
00651e5f 7406                     je 0x651e67
00651e61 f641f801                 test byte ptr [rcx - 8], 1
00651e65 75e9                     jne 0x651e50
00651e67 b001                     mov al, 1
00651e69 eb54                     jmp 0x651ebf
00651e6b 4c3b7058                 cmp r14, qword ptr [rax + 0x58]
00651e6f 722f                     jb 0x651ea0
00651e71 488b4060                 mov rax, qword ptr [rax + 0x60]
00651e75 48034758                 add rax, qword ptr [rdi + 0x58]
00651e79 4c3bf0                   cmp r14, rax
00651e7c 7322                     jae 0x651ea0
00651e7e 498bd6                   mov rdx, r14
00651e81 488bcf                   mov rcx, rdi
00651e84 e8579bc600               call 0x12bb9e0
00651e89 418b46f8                 mov eax, dword ptr [r14 - 8]
00651e8d 48d1e8                   shr rax, 1
00651e90 48298798000000           sub qword ptr [rdi + 0x98], rax
00651e97 b001                     mov al, 1
00651e99 41834ef801               or dword ptr [r14 - 8], 1
00651e9e eb1f                     jmp 0x651ebf
00651ea0 32c0                     xor al, al
00651ea2 eb1b                     jmp 0x651ebf
00651ea4 0fb7d3                   movzx edx, bx
00651ea7 498bcf                   mov rcx, r15
00651eaa e8615ec600               call 0x12b7d10
00651eaf 498bd6                   mov rdx, r14
00651eb2 488b08                   mov rcx, qword ptr [rax]
00651eb5 4c8b4120                 mov r8, qword ptr [rcx + 0x20]
00651eb9 488bc8                   mov rcx, rax
00651ebc 41ffd0                   call r8
00651ebf 84c0                     test al, al
00651ec1 0f8590010000             jne 0x652057
00651ec7 49837f0800               cmp qword ptr [r15 + 8], 0
00651ecc 7440                     je 0x651f0e
00651ece 498b4708                 mov rax, qword ptr [r15 + 8]
00651ed2 488bc8                   mov rcx, rax
00651ed5 488b10                   mov rdx, qword ptr [rax]
00651ed8 ff5238                   call qword ptr [rdx + 0x38]
00651edb 84c0                     test al, al
00651edd 742f                     je 0x651f0e
00651edf 440fb7c3                 movzx r8d, bx
00651ee3 488d9570010000           lea rdx, [rbp + 0x170]
00651eea 498bcf                   mov rcx, r15
00651eed e82e38c600               call 0x12b5720
00651ef2 4533c9                   xor r9d, r9d
00651ef5 44896c2420               mov dword ptr [rsp + 0x20], r13d
00651efa 498bd6                   mov rdx, r14
00651efd 498bcf                   mov rcx, r15
00651f00 440fb700                 movzx r8d, word ptr [rax]
00651f04 e88758c600               call 0x12b7790
00651f09 e949010000               jmp 0x652057
00651f0e b8ad000000               mov eax, 0xad
00651f13 663bd8                   cmp bx, ax
00651f16 7350                     jae 0x651f68
00651f18 488dbb62010000           lea rdi, [rbx + 0x162]
00651f1f 48c1e704                 shl rdi, 4
00651f23 4903ff                   add rdi, r15
00651f26 0fb7470c                 movzx eax, word ptr [rdi + 0xc]
00651f2a 6639470a                 cmp word ptr [rdi + 0xa], ax
00651f2e 7507                     jne 0x651f37
00651f30 440fb7470a               movzx r8d, word ptr [rdi + 0xa]
00651f35 eb3a                     jmp 0x651f71
00651f37 488b1db288bb01           mov rbx, qword ptr [rip + 0x1bb88b2]
00651f3e 4c89ad68010000           mov qword ptr [rbp + 0x168], r13
00651f45 ff150d846101             call qword ptr [rip + 0x161840d]
00651f4b 898568010000             mov dword ptr [rbp + 0x168], eax
00651f51 48399d68010000           cmp qword ptr [rbp + 0x168], rbx
00651f58 7507                     jne 0x651f61
00651f5a 440fb7470a               movzx r8d, word ptr [rdi + 0xa]
00651f5f eb10                     jmp 0x651f71
00651f61 440fb7470c               movzx r8d, word ptr [rdi + 0xc]
00651f66 eb09                     jmp 0x651f71
00651f68 450fb7845fbe100000       movzx r8d, word ptr [r15 + rbx*2 + 0x10be]
00651f71 4533c9                   xor r9d, r9d
00651f74 44896c2420               mov dword ptr [rsp + 0x20], r13d
00651f79 498bd6                   mov rdx, r14
00651f7c 498bcf                   mov rcx, r15
00651f7f e80c58c600               call 0x12b7790
00651f84 e9ce000000               jmp 0x652057
00651f89 0fb7d3                   movzx edx, bx
00651f8c 498bcf                   mov rcx, r15
00651f8f e87c5dc600               call 0x12b7d10
00651f94 498bd6                   mov rdx, r14
00651f97 488b08                   mov rcx, qword ptr [rax]
00651f9a 4c8b4120                 mov r8, qword ptr [rcx + 0x20]
00651f9e 488bc8                   mov rcx, rax
00651fa1 41ffd0                   call r8
00651fa4 84c0                     test al, al
00651fa6 0f85ab000000             jne 0x652057
00651fac b8ad000000               mov eax, 0xad
00651fb1 663bd8                   cmp bx, ax
00651fb4 7356                     jae 0x65200c
00651fb6 4c8dab62010000           lea r13, [rbx + 0x162]
00651fbd 49c1e504                 shl r13, 4
00651fc1 4d03ef                   add r13, r15
00651fc4 410fb7450c               movzx eax, word ptr [r13 + 0xc]
00651fc9 664139450a               cmp word ptr [r13 + 0xa], ax
00651fce 7507                     jne 0x651fd7
00651fd0 410fb7450a               movzx eax, word ptr [r13 + 0xa]
00651fd5 eb3e                     jmp 0x652015
00651fd7 488b3d1288bb01           mov rdi, qword ptr [rip + 0x1bb8812]
00651fde 48c7856801000000000000   mov qword ptr [rbp + 0x168], 0
00651fe9 ff1569836101             call qword ptr [rip + 0x1618369]
00651fef 898568010000             mov dword ptr [rbp + 0x168], eax
00651ff5 4839bd68010000           cmp qword ptr [rbp + 0x168], rdi
00651ffc 7507                     jne 0x652005
00651ffe 410fb7450a               movzx eax, word ptr [r13 + 0xa]
00652003 eb10                     jmp 0x652015
00652005 410fb7450c               movzx eax, word ptr [r13 + 0xc]
0065200a eb09                     jmp 0x652015
0065200c 410fb7845fbe100000       movzx eax, word ptr [r15 + rbx*2 + 0x10be]
00652015 b9a5000000               mov ecx, 0xa5
0065201a 663bc1                   cmp ax, cx
0065201d 498bcf                   mov rcx, r15
00652020 0f84f1000000             je 0x652117
00652026 440fb7c3                 movzx r8d, bx
0065202a 488d9570010000           lea rdx, [rbp + 0x170]
00652031 e8ea36c600               call 0x12b5720
00652036 4c8d0d83226e01           lea r9, [rip + 0x16e2283]
0065203d c744242018020000         mov dword ptr [rsp + 0x20], 0x218
00652045 498bd6                   mov rdx, r14
00652048 498bcf                   mov rcx, r15
0065204b 440fb700                 movzx r8d, word ptr [rax]
0065204f e83c57c600               call 0x12b7790
00652054 4533ed                   xor r13d, r13d
00652057 4c8bb598010000           mov r14, qword ptr [rbp + 0x198]
0065205e 41833e02                 cmp dword ptr [r14], 2
00652062 747d                     je 0x6520e1
00652064 41833e01                 cmp dword ptr [r14], 1
00652068 7477                     je 0x6520e1
0065206a 41833e04                 cmp dword ptr [r14], 4
0065206e 7471                     je 0x6520e1
00652070 488d8e80020000           lea rcx, [rsi + 0x280]
00652077 e854f3c600               call 0x12c13d0
0065207c 488d55c8                 lea rdx, [rbp - 0x38]
00652080 488d4df8                 lea rcx, [rbp - 8]
00652084 e877fdfdff               call 0x631e00
00652089 0fb745f8                 movzx eax, word ptr [rbp - 8]
0065208d 4c8d4590                 lea r8, [rbp - 0x70]
00652091 66894590                 mov word ptr [rbp - 0x70], ax
00652095 488d542440               lea rdx, [rsp + 0x40]
0065209a 488b4510                 mov rax, qword ptr [rbp + 0x10]
0065209e 488d8e98010000           lea rcx, [rsi + 0x198]
006520a5 488945a8                 mov qword ptr [rbp - 0x58], rax
006520a9 488b4518                 mov rax, qword ptr [rbp + 0x18]
006520ad 488945b0                 mov qword ptr [rbp - 0x50], rax
006520b1 488b4500                 mov rax, qword ptr [rbp]
006520b5 48894598                 mov qword ptr [rbp - 0x68], rax
006520b9 488b4508                 mov rax, qword ptr [rbp + 8]
006520bd 488945a0                 mov qword ptr [rbp - 0x60], rax
006520c1 8b45f0                   mov eax, dword ptr [rbp - 0x10]
006520c4 8945b8                   mov dword ptr [rbp - 0x48], eax
006520c7 4c8965c0                 mov qword ptr [rbp - 0x40], r12
006520cb e8e0170000               call 0x6538b0
006520d0 488d4d90                 lea rcx, [rbp - 0x70]
006520d4 e887fefdff               call 0x631f60
006520d9 4c89ae80020000           mov qword ptr [rsi + 0x280], r13
006520e0 90                       nop
006520e1 488b9d50010000           mov rbx, qword ptr [rbp + 0x150]
006520e8 4885db                   test rbx, rbx
006520eb 0f84ec000000             je 0x6521dd
006520f1 4d85e4                   test r12, r12
006520f4 0f85b4000000             jne 0x6521ae
006520fa 41833e02                 cmp dword ptr [r14], 2
006520fe ba01000000               mov edx, 1
00652103 488b03                   mov rax, qword ptr [rbx]
00652106 488bcb                   mov rcx, rbx
00652109 0f859c000000             jne 0x6521ab
0065210f ff5010                   call qword ptr [rax + 0x10]
00652112 e997000000               jmp 0x6521ae
00652117 498bd6                   mov rdx, r14
0065211a e89159c600               call 0x12b7ab0
0065211f 4885c0                   test rax, rax
00652122 740f                     je 0x652133
00652124 4c8b00                   mov r8, qword ptr [rax]
00652127 498bd6                   mov rdx, r14
0065212a 488bc8                   mov rcx, rax
0065212d 41ff5018                 call qword ptr [r8 + 0x18]
00652131 b001                     mov al, 1
00652133 84c0                     test al, al
00652135 0f8519ffffff             jne 0x652054
0065213b 41384705                 cmp byte ptr [r15 + 5], al
0065213f 0f840fffffff             je 0x652054
00652145 498bce                   mov rcx, r14
00652148 e82b895d01               call 0x1c2aa78
0065214d e902ffffff               jmp 0x652054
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
0065217e 488b8590010000           mov rax, qword ptr [rbp + 0x190]
00652185 4c8d4c2468               lea r9, [rsp + 0x68]
0065218a 448b8570010000           mov r8d, dword ptr [rbp + 0x170]
00652191 498bd4                   mov rdx, r12
00652194 4c89742428               mov qword ptr [rsp + 0x28], r14
00652199 488bce                   mov rcx, rsi
0065219c 4889442420               mov qword ptr [rsp + 0x20], rax
006521a1 e8caefffff               call 0x651170
006521a6 e9b3feffff               jmp 0x65205e
006521ab ff5008                   call qword ptr [rax + 8]
006521ae 488b03                   mov rax, qword ptr [rbx]
006521b1 488bcb                   mov rcx, rbx
006521b4 4c634e18                 movsxd r9, dword ptr [rsi + 0x18]
006521b8 448b867c030000           mov r8d, dword ptr [rsi + 0x37c]
006521bf 8b9678030000             mov edx, dword ptr [rsi + 0x378]
006521c5 4c8b5020                 mov r10, qword ptr [rax + 0x20]
006521c9 488b8630020000           mov rax, qword ptr [rsi + 0x230]
006521d0 482b86a0010000           sub rax, qword ptr [rsi + 0x1a0]
006521d7 4c2bc8                   sub r9, rax
006521da 41ffd2                   call r10
006521dd 488d4dc8                 lea rcx, [rbp - 0x38]
006521e1 e87afdfdff               call 0x631f60
006521e6 48817d8880000000         cmp qword ptr [rbp - 0x78], 0x80
006521ee 4c8bbc2410020000         mov r15, qword ptr [rsp + 0x210]
006521f6 4c8bac2460020000         mov r13, qword ptr [rsp + 0x260]
006521fe 763d                     jbe 0x65223d
