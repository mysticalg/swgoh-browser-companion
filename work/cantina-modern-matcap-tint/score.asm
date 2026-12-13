00632c40 4053                     push rbx
00632c42 56                       push rsi
00632c43 57                       push rdi
00632c44 4881ece0000000           sub rsp, 0xe0
00632c4b f641203f                 test byte ptr [rcx + 0x20], 0x3f
00632c4f 488d4208                 lea rax, [rdx + 8]
00632c53 488b7920                 mov rdi, qword ptr [rcx + 0x20]
00632c57 41bb00000000             mov r11d, 0
00632c5d 458bc3                   mov r8d, r11d
00632c60 410f95c0                 setne r8b
00632c64 48c1ef06                 shr rdi, 6
00632c68 4903f8                   add rdi, r8
00632c6b 48817a2080000000         cmp qword ptr [rdx + 0x20], 0x80
00632c73 7603                     jbe 0x632c78
00632c75 488b00                   mov rax, qword ptr [rax]
00632c78 4881792080000000         cmp qword ptr [rcx + 0x20], 0x80
00632c80 488d7108                 lea rsi, [rcx + 8]
00632c84 7603                     jbe 0x632c89
00632c86 488b36                   mov rsi, qword ptr [rsi]
00632c89 418bdb                   mov ebx, r11d
00632c8c 381d2805c301             cmp byte ptr [rip + 0x1c30528], bl
00632c92 743c                     je 0x632cd0
00632c94 4885ff                   test rdi, rdi
00632c97 0f841a040000             je 0x6330b7
00632c9d 482bf0                   sub rsi, rax
00632ca0 4c8b0406                 mov r8, qword ptr [rsi + rax]
00632ca4 488d4008                 lea rax, [rax + 8]
00632ca8 498bc8                   mov rcx, r8
00632cab 49f7d0                   not r8
00632cae 482348f8                 and rcx, qword ptr [rax - 8]
00632cb2 4c2340f8                 and r8, qword ptr [rax - 8]
00632cb6 f3480fb8c9               popcnt rcx, rcx
00632cbb 4403d9                   add r11d, ecx
00632cbe f3490fb8c8               popcnt rcx, r8
00632cc3 03d9                     add ebx, ecx
00632cc5 4883ef01                 sub rdi, 1
00632cc9 75d5                     jne 0x632ca0
00632ccb e9e7030000               jmp 0x6330b7
00632cd0 498bd3                   mov rdx, r11
00632cd3 4885ff                   test rdi, rdi
00632cd6 0f84db030000             je 0x6330b7
00632cdc 4883ff04                 cmp rdi, 4
00632ce0 0f82da020000             jb 0x632fc0
00632ce6 833deb1db10106           cmp dword ptr [rip + 0x1b11deb], 6
00632ced 0f8ccd020000             jl 0x632fc0
00632cf3 660f6f2d65979601         movdqa xmm5, xmmword ptr [rip + 0x1969765]
00632cfb 0f57c0                   xorps xmm0, xmm0
00632cfe 0f29b424c0000000         movaps xmmword ptr [rsp + 0xc0], xmm6
00632d06 0f57c9                   xorps xmm1, xmm1
00632d09 0f29bc24b0000000         movaps xmmword ptr [rsp + 0xb0], xmm7
00632d11 488bcf                   mov rcx, rdi
00632d14 440f298424a0000000       movaps xmmword ptr [rsp + 0xa0], xmm8
00632d1d 4883e1fc                 and rcx, 0xfffffffffffffffc
00632d21 440f298c2490000000       movaps xmmword ptr [rsp + 0x90], xmm9
00632d2a 440f29942480000000       movaps xmmword ptr [rsp + 0x80], xmm10
00632d33 66440f6f1504a49601       movdqa xmm10, xmmword ptr [rip + 0x196a404]
00632d3c 440f295c2470             movaps xmmword ptr [rsp + 0x70], xmm11
00632d42 66440f6f1d05969601       movdqa xmm11, xmmword ptr [rip + 0x1969605]
00632d4b 440f29642460             movaps xmmword ptr [rsp + 0x60], xmm12
00632d51 66440f6f2566969601       movdqa xmm12, xmmword ptr [rip + 0x1969666]
00632d5a 440f296c2450             movaps xmmword ptr [rsp + 0x50], xmm13
00632d60 66440f6f2d37969601       movdqa xmm13, xmmword ptr [rip + 0x1969637]
00632d69 660f7f442430             movdqa xmmword ptr [rsp + 0x30], xmm0
00632d6f f3440f7e4c2430           movq xmm9, qword ptr [rsp + 0x30]
00632d76 660f7f442420             movdqa xmmword ptr [rsp + 0x20], xmm0
00632d7c f3440f7e442420           movq xmm8, qword ptr [rsp + 0x20]
00632d83 660f7f4c2410             movdqa xmmword ptr [rsp + 0x10], xmm1
00632d89 f30f7e7c2410             movq xmm7, qword ptr [rsp + 0x10]
00632d8f 660f7f0c24               movdqa xmmword ptr [rsp], xmm1
00632d94 f30f7e3424               movq xmm6, qword ptr [rsp]
00632d99 440f29742440             movaps xmmword ptr [rsp + 0x40], xmm14
00632d9f 90                       nop
00632da0 f30f6f18                 movdqu xmm3, xmmword ptr [rax]
00632da4 f30f6f26                 movdqu xmm4, xmmword ptr [rsi]
00632da8 660f6fd4                 movdqa xmm2, xmm4
00632dac 0f55e3                   andnps xmm4, xmm3
00632daf 0f54d3                   andps xmm2, xmm3
00632db2 f30f6f5810               movdqu xmm3, xmmword ptr [rax + 0x10]
00632db7 660f6fc2                 movdqa xmm0, xmm2
00632dbb 660f73d001               psrlq xmm0, 1
00632dc0 410f54c2                 andps xmm0, xmm10
00632dc4 660ffbd0                 psubq xmm2, xmm0
00632dc8 660f6fca                 movdqa xmm1, xmm2
00632dcc 0f54d5                   andps xmm2, xmm5
00632dcf 660f73d102               psrlq xmm1, 2
00632dd4 0f54cd                   andps xmm1, xmm5
00632dd7 660fd4ca                 paddq xmm1, xmm2
00632ddb 660f6fc1                 movdqa xmm0, xmm1
00632ddf 660f73d004               psrlq xmm0, 4
00632de4 660fd4c1                 paddq xmm0, xmm1
00632de8 410f54c4                 andps xmm0, xmm12
00632dec 62d2fd0840cb             vpmullq xmm1, xmm0, xmm11
00632df2 660f73d138               psrlq xmm1, 0x38
00632df7 f3410f7ec1               movq xmm0, xmm9
00632dfc 66410f3800cd             pshufb xmm1, xmm13
00632e02 660ffec8                 paddd xmm1, xmm0
00632e06 660f6fc4                 movdqa xmm0, xmm4
00632e0a 660f73d001               psrlq xmm0, 1
00632e0f f3440f7ec9               movq xmm9, xmm1
00632e14 410f54c2                 andps xmm0, xmm10
00632e18 660ffbe0                 psubq xmm4, xmm0
00632e1c 660f6fcc                 movdqa xmm1, xmm4
00632e20 0f54e5                   andps xmm4, xmm5
00632e23 660f73d102               psrlq xmm1, 2
00632e28 0f54cd                   andps xmm1, xmm5
00632e2b 660fd4cc                 paddq xmm1, xmm4
00632e2f f30f6f6610               movdqu xmm4, xmmword ptr [rsi + 0x10]
00632e34 660f6fc1                 movdqa xmm0, xmm1
00632e38 660f73d004               psrlq xmm0, 4
00632e3d 660f6fd4                 movdqa xmm2, xmm4
00632e41 660fd4c1                 paddq xmm0, xmm1
00632e45 0f54d3                   andps xmm2, xmm3
00632e48 410f54c4                 andps xmm0, xmm12
00632e4c 0f55e3                   andnps xmm4, xmm3
00632e4f 62d2fd0840cb             vpmullq xmm1, xmm0, xmm11
00632e55 660f73d138               psrlq xmm1, 0x38
00632e5a f30f7ec7                 movq xmm0, xmm7
00632e5e 66410f3800cd             pshufb xmm1, xmm13
00632e64 660ffec8                 paddd xmm1, xmm0
00632e68 660f6fc2                 movdqa xmm0, xmm2
00632e6c 660f73d001               psrlq xmm0, 1
00632e71 f30f7ef9                 movq xmm7, xmm1
00632e75 410f54c2                 andps xmm0, xmm10
00632e79 660ffbd0                 psubq xmm2, xmm0
00632e7d 660f6fca                 movdqa xmm1, xmm2
00632e81 0f54d5                   andps xmm2, xmm5
00632e84 660f73d102               psrlq xmm1, 2
00632e89 0f54cd                   andps xmm1, xmm5
00632e8c 660fd4ca                 paddq xmm1, xmm2
00632e90 660f6fc1                 movdqa xmm0, xmm1
00632e94 660f73d004               psrlq xmm0, 4
00632e99 660fd4c1                 paddq xmm0, xmm1
00632e9d 410f54c4                 andps xmm0, xmm12
00632ea1 62d2fd0840cb             vpmullq xmm1, xmm0, xmm11
00632ea7 660f73d138               psrlq xmm1, 0x38
00632eac f3410f7ec0               movq xmm0, xmm8
00632eb1 66410f3800cd             pshufb xmm1, xmm13
00632eb7 660ffec8                 paddd xmm1, xmm0
00632ebb 660f6fc4                 movdqa xmm0, xmm4
00632ebf 660f73d001               psrlq xmm0, 1
00632ec4 f3440f7ec1               movq xmm8, xmm1
00632ec9 410f54c2                 andps xmm0, xmm10
00632ecd 660ffbe0                 psubq xmm4, xmm0
00632ed1 660f6fcc                 movdqa xmm1, xmm4
00632ed5 0f54e5                   andps xmm4, xmm5
00632ed8 660f73d102               psrlq xmm1, 2
00632edd 0f54cd                   andps xmm1, xmm5
00632ee0 660fd4cc                 paddq xmm1, xmm4
00632ee4 660f6fc1                 movdqa xmm0, xmm1
00632ee8 660f73d004               psrlq xmm0, 4
00632eed 660fd4c1                 paddq xmm0, xmm1
00632ef1 410f54c4                 andps xmm0, xmm12
00632ef5 62d2fd0840cb             vpmullq xmm1, xmm0, xmm11
00632efb 660f73d138               psrlq xmm1, 0x38
00632f00 f30f7ec6                 movq xmm0, xmm6
00632f04 66410f3800cd             pshufb xmm1, xmm13
00632f0a 4883c020                 add rax, 0x20
00632f0e 4883c620                 add rsi, 0x20
00632f12 4883c204                 add rdx, 4
00632f16 660ffec8                 paddd xmm1, xmm0
00632f1a f30f7ef1                 movq xmm6, xmm1
00632f1e 483bd1                   cmp rdx, rcx
00632f21 0f8279feffff             jb 0x632da0
00632f27 440f28742440             movaps xmm14, xmmword ptr [rsp + 0x40]
00632f2d f30f7ec7                 movq xmm0, xmm7
00632f31 440f286c2450             movaps xmm13, xmmword ptr [rsp + 0x50]
00632f37 f30f7ece                 movq xmm1, xmm6
00632f3b 440f28642460             movaps xmm12, xmmword ptr [rsp + 0x60]
00632f41 660ffec8                 paddd xmm1, xmm0
00632f45 440f285c2470             movaps xmm11, xmmword ptr [rsp + 0x70]
00632f4b f30f7ec1                 movq xmm0, xmm1
00632f4f 440f28942480000000       movaps xmm10, xmmword ptr [rsp + 0x80]
00632f58 f30f7ed0                 movq xmm2, xmm0
00632f5c 0f28bc24b0000000         movaps xmm7, xmmword ptr [rsp + 0xb0]
00632f64 660f6fc2                 movdqa xmm0, xmm2
00632f68 0f28b424c0000000         movaps xmm6, xmmword ptr [rsp + 0xc0]
00632f70 f3410f7ec8               movq xmm1, xmm8
00632f75 440f288424a0000000       movaps xmm8, xmmword ptr [rsp + 0xa0]
00632f7e 660f73d804               psrldq xmm0, 4
00632f83 660ffed0                 paddd xmm2, xmm0
00632f87 f3410f7ec1               movq xmm0, xmm9
00632f8c 440f288c2490000000       movaps xmm9, xmmword ptr [rsp + 0x90]
00632f95 660ffec8                 paddd xmm1, xmm0
00632f99 660f7ed3                 movd ebx, xmm2
00632f9d f30f7ec1                 movq xmm0, xmm1
00632fa1 f30f7ed0                 movq xmm2, xmm0
00632fa5 660f6fc2                 movdqa xmm0, xmm2
00632fa9 660f73d804               psrldq xmm0, 4
00632fae 660ffed0                 paddd xmm2, xmm0
00632fb2 66410f7ed3               movd r11d, xmm2
00632fb7 483bd7                   cmp rdx, rdi
00632fba 0f83f7000000             jae 0x6330b7
00632fc0 4889ac2408010000         mov qword ptr [rsp + 0x108], rbp
00632fc8 482bf0                   sub rsi, rax
00632fcb 4c89a42410010000         mov qword ptr [rsp + 0x110], r12
00632fd3 482bfa                   sub rdi, rdx
00632fd6 4c89b424d8000000         mov qword ptr [rsp + 0xd8], r14
00632fde 48bd3333333333333333     movabs rbp, 0x3333333333333333
00632fe8 4c89bc24d0000000         mov qword ptr [rsp + 0xd0], r15
00632ff0 49be5555555555555555     movabs r14, 0x5555555555555555
00632ffa 49bf0f0f0f0f0f0f0f0f     movabs r15, 0xf0f0f0f0f0f0f0f
00633004 49bc0101010101010101     movabs r12, 0x101010101010101
0063300e 6690                     nop
00633010 4c8b1406                 mov r10, qword ptr [rsi + rax]
00633014 488d4008                 lea rax, [rax + 8]
00633018 4d8bc2                   mov r8, r10
0063301b 49f7d2                   not r10
0063301e 4c2340f8                 and r8, qword ptr [rax - 8]
00633022 4c2350f8                 and r10, qword ptr [rax - 8]
00633026 498bc8                   mov rcx, r8
00633029 48d1e9                   shr rcx, 1
0063302c 4923ce                   and rcx, r14
0063302f 4c2bc1                   sub r8, rcx
00633032 498bd0                   mov rdx, r8
00633035 4c23c5                   and r8, rbp
00633038 48c1ea02                 shr rdx, 2
0063303c 4823d5                   and rdx, rbp
0063303f 4903d0                   add rdx, r8
00633042 488bca                   mov rcx, rdx
00633045 48c1e904                 shr rcx, 4
00633049 4803ca                   add rcx, rdx
0063304c 4923cf                   and rcx, r15
0063304f 490fafcc                 imul rcx, r12
00633053 48c1e938                 shr rcx, 0x38
00633057 4403d9                   add r11d, ecx
0063305a 498bca                   mov rcx, r10
0063305d 48d1e9                   shr rcx, 1
00633060 4923ce                   and rcx, r14
00633063 4c2bd1                   sub r10, rcx
00633066 498bd2                   mov rdx, r10
00633069 4c23d5                   and r10, rbp
0063306c 48c1ea02                 shr rdx, 2
00633070 4823d5                   and rdx, rbp
00633073 4903d2                   add rdx, r10
00633076 488bca                   mov rcx, rdx
00633079 48c1e904                 shr rcx, 4
0063307d 4803ca                   add rcx, rdx
00633080 4923cf                   and rcx, r15
00633083 490fafcc                 imul rcx, r12
00633087 48c1e938                 shr rcx, 0x38
0063308b 03d9                     add ebx, ecx
0063308d 4883ef01                 sub rdi, 1
00633091 0f8579ffffff             jne 0x633010
00633097 4c8bbc24d0000000         mov r15, qword ptr [rsp + 0xd0]
0063309f 4c8bb424d8000000         mov r14, qword ptr [rsp + 0xd8]
006330a7 4c8ba42410010000         mov r12, qword ptr [rsp + 0x110]
006330af 488bac2408010000         mov rbp, qword ptr [rsp + 0x108]
006330b7 c1e304                   shl ebx, 4
006330ba 442bdb                   sub r11d, ebx
006330bd 418bc3                   mov eax, r11d
006330c0 4881c4e0000000           add rsp, 0xe0
006330c7 5f                       pop rdi
006330c8 5e                       pop rsi
006330c9 5b                       pop rbx
006330ca c3                       ret
