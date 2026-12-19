00634580 48895c2410               mov qword ptr [rsp + 0x10], rbx
00634585 4889742418               mov qword ptr [rsp + 0x18], rsi
0063458a 57                       push rdi
0063458b 4883ec20                 sub rsp, 0x20
0063458f 488bda                   mov rbx, rdx
00634592 488bf1                   mov rsi, rcx
00634595 488b5120                 mov rdx, qword ptr [rcx + 0x20]
00634599 498bf8                   mov rdi, r8
0063459c 498bc8                   mov rcx, r8
0063459f e89cdaffff               call 0x632040
006345a4 48817b2080000000         cmp qword ptr [rbx + 0x20], 0x80
006345ac 4c8d5308                 lea r10, [rbx + 8]
006345b0 7603                     jbe 0x6345b5
006345b2 4d8b12                   mov r10, qword ptr [r10]
006345b5 f643203f                 test byte ptr [rbx + 0x20], 0x3f
006345b9 ba00000000               mov edx, 0
006345be 488b4320                 mov rax, qword ptr [rbx + 0x20]
006345c2 448bda                   mov r11d, edx
006345c5 410f95c3                 setne r11b
006345c9 48c1e806                 shr rax, 6
006345cd 4c03d8                   add r11, rax
006345d0 741e                     je 0x6345f0
006345d2 4d8b0a                   mov r9, qword ptr [r10]
006345d5 4d85c9                   test r9, r9
006345d8 7416                     je 0x6345f0
006345da 490fbcc9                 bsf rcx, r9
006345de b8ffffffff               mov eax, 0xffffffff
006345e3 0f45c1                   cmovne eax, ecx
006345e6 4898                     cdqe
006345e8 490fb3c1                 btr r9, rax
006345ec eb34                     jmp 0x634622
006345ee 6690                     nop
006345f0 48ffc2                   inc rdx
006345f3 493bd3                   cmp rdx, r11
006345f6 0f83af000000             jae 0x6346ab
006345fc 4d8b0cd2                 mov r9, qword ptr [r10 + rdx*8]
00634600 4d85c9                   test r9, r9
00634603 74eb                     je 0x6345f0
00634605 490fbcc9                 bsf rcx, r9
00634609 b8ffffffff               mov eax, 0xffffffff
0063460e 0f45c1                   cmovne eax, ecx
00634611 4863c8                   movsxd rcx, eax
00634614 0fb7c2                   movzx eax, dx
00634617 66c1e006                 shl ax, 6
0063461b 490fb3c9                 btr r9, rcx
0063461f 6603c1                   add ax, cx
00634622 48896c2430               mov qword ptr [rsp + 0x30], rbp
00634627 bdffff0000               mov ebp, 0xffff
0063462c 663bc5                   cmp ax, bp
0063462f 7475                     je 0x6346a6
00634631 0fb7c8                   movzx ecx, ax
00634634 488b06                   mov rax, qword ptr [rsi]
00634637 0fb70448                 movzx eax, word ptr [rax + rcx*2]
0063463b 663bc5                   cmp ax, bp
0063463e 743c                     je 0x63467c
00634640 0fb6c8                   movzx ecx, al
00634643 448bc0                   mov r8d, eax
00634646 80e13f                   and cl, 0x3f
00634649 49c1e806                 shr r8, 6
0063464d bb01000000               mov ebx, 1
00634652 48d3e3                   shl rbx, cl
00634655 48817f2080000000         cmp qword ptr [rdi + 0x20], 0x80
0063465d 7707                     ja 0x634666
0063465f 4a095cc708               or qword ptr [rdi + r8*8 + 8], rbx
00634664 eb16                     jmp 0x63467c
00634666 488b4708                 mov rax, qword ptr [rdi + 8]
0063466a 4a091cc0                 or qword ptr [rax + r8*8], rbx
0063466e eb0c                     jmp 0x63467c
00634670 48ffc2                   inc rdx
00634673 493bd3                   cmp rdx, r11
00634676 732e                     jae 0x6346a6
00634678 4d8b0cd2                 mov r9, qword ptr [r10 + rdx*8]
0063467c 4d85c9                   test r9, r9
0063467f 74ef                     je 0x634670
00634681 490fbcc1                 bsf rax, r9
00634685 b9ffffffff               mov ecx, 0xffffffff
0063468a 0f45c8                   cmovne ecx, eax
0063468d 4863c1                   movsxd rax, ecx
00634690 0fb7ca                   movzx ecx, dx
00634693 66c1e106                 shl cx, 6
00634697 490fb3c1                 btr r9, rax
0063469b 6603c8                   add cx, ax
0063469e 0fb7c1                   movzx eax, cx
006346a1 663bcd                   cmp cx, bp
006346a4 758b                     jne 0x634631
006346a6 488b6c2430               mov rbp, qword ptr [rsp + 0x30]
006346ab 488b5c2438               mov rbx, qword ptr [rsp + 0x38]
006346b0 488b742440               mov rsi, qword ptr [rsp + 0x40]
006346b5 4883c420                 add rsp, 0x20
006346b9 5f                       pop rdi
006346ba c3                       ret
