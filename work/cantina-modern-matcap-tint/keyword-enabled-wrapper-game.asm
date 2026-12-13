045291a0 48895c2410               mov qword ptr [rsp + 0x10], rbx
045291a5 56                       push rsi
045291a6 57                       push rdi
045291a7 4156                     push r14
045291a9 4883ec50                 sub rsp, 0x50
045291ad 488bf2                   mov rsi, rdx
045291b0 488bf9                   mov rdi, rcx
045291b3 803d6cb65f0100           cmp byte ptr [rip + 0x15fb66c], 0
045291ba 754b                     jne 0x4529207
045291bc 488d0d4d3f3101           lea rcx, [rip + 0x1313f4d]
045291c3 e8087ee3fb               call 0x360fd0
045291c8 f0830c2400               lock or dword ptr [rsp], 0
045291cd 488d0d344d3901           lea rcx, [rip + 0x1394d34]
045291d4 e8f77de3fb               call 0x360fd0
045291d9 f0830c2400               lock or dword ptr [rsp], 0
045291de 488d0dcbf73601           lea rcx, [rip + 0x136f7cb]
045291e5 e8e67de3fb               call 0x360fd0
045291ea f0830c2400               lock or dword ptr [rsp], 0
045291ef 488d0da27a3601           lea rcx, [rip + 0x1367aa2]
045291f6 e8d57de3fb               call 0x360fd0
045291fb f0830c2400               lock or dword ptr [rsp], 0
04529200 c6051fb65f0101           mov byte ptr [rip + 0x15fb61f], 1
04529207 33db                     xor ebx, ebx
04529209 48899c2488000000         mov qword ptr [rsp + 0x88], rbx
04529211 0f57c0                   xorps xmm0, xmm0
04529214 0f11442430               movups xmmword ptr [rsp + 0x30], xmm0
04529219 885c2470                 mov byte ptr [rsp + 0x70], bl
0452921d 48895c2440               mov qword ptr [rsp + 0x40], rbx
04529222 488d842488000000         lea rax, [rsp + 0x88]
0452922a 4889442448               mov qword ptr [rsp + 0x48], rax
0452922f 4885ff                   test rdi, rdi
04529232 0f8410010000             je 0x4529348
04529238 4c8b7710                 mov r14, qword ptr [rdi + 0x10]
0452923c 4d85f6                   test r14, r14
0452923f 0f84f9000000             je 0x452933e
04529245 4885f6                   test rsi, rsi
04529248 7461                     je 0x45292ab
0452924a 395e10                   cmp dword ptr [rsi + 0x10], ebx
0452924d 751b                     jne 0x452926a
0452924f 48895c2438               mov qword ptr [rsp + 0x38], rbx
04529254 48c744243001000000       mov qword ptr [rsp + 0x30], 1
0452925d 0f28442430               movaps xmm0, xmmword ptr [rsp + 0x30]
04529262 660f7f442430             movdqa xmmword ptr [rsp + 0x30], xmm0
04529268 eb46                     jmp 0x45292b0
0452926a 803db5f55d0100           cmp byte ptr [rip + 0x15df5b5], 0
04529271 7518                     jne 0x452928b
04529273 488d0dc6c73d01           lea rcx, [rip + 0x13dc7c6]
0452927a e8517de3fb               call 0x360fd0
0452927f f0830c2400               lock or dword ptr [rsp], 0
04529284 c6059bf55d0101           mov byte ptr [rip + 0x15df59b], 1
0452928b 8b4e10                   mov ecx, dword ptr [rsi + 0x10]
0452928e 488d4614                 lea rax, [rsi + 0x14]
04529292 85c9                     test ecx, ecx
04529294 480f44c3                 cmove rax, rbx
04529298 4889842488000000         mov qword ptr [rsp + 0x88], rax
045292a0 4889442430               mov qword ptr [rsp + 0x30], rax
045292a5 894c2438                 mov dword ptr [rsp + 0x38], ecx
045292a9 eb05                     jmp 0x45292b0
045292ab 0f11442430               movups xmmword ptr [rsp + 0x30], xmm0
045292b0 488b0d514c3901           mov rcx, qword ptr [rip + 0x1394c51]
045292b7 83b9e400000000           cmp dword ptr [rcx + 0xe4], 0
045292be 7505                     jne 0x45292c5
045292c0 e8fb3be3fb               call 0x35cec0
045292c5 488b05c4b55f01           mov rax, qword ptr [rip + 0x15fb5c4]
045292cc 4885c0                   test rax, rax
045292cf 7518                     jne 0x45292e9
045292d1 488d0dc84f6e00           lea rcx, [rip + 0x6e4fc8]
045292d8 e8731ce4fb               call 0x36af50
045292dd 4885c0                   test rax, rax
045292e0 7446                     je 0x4529328
045292e2 488905a7b55f01           mov qword ptr [rip + 0x15fb5a7], rax
045292e9 488d542430               lea rdx, [rsp + 0x30]
045292ee 498bce                   mov rcx, r14
045292f1 ffd0                     call rax
045292f3 88442470                 mov byte ptr [rsp + 0x70], al
045292f7 48899c2488000000         mov qword ptr [rsp + 0x88], rbx
045292ff eb19                     jmp 0x452931a
04529301 33db                     xor ebx, ebx
04529303 48899c2488000000         mov qword ptr [rsp + 0x88], rbx
0452930b 488b4c2440               mov rcx, qword ptr [rsp + 0x40]
04529310 4885c9                   test rcx, rcx
04529313 7539                     jne 0x452934e
04529315 0fb6442470               movzx eax, byte ptr [rsp + 0x70]
0452931a 488b5c2478               mov rbx, qword ptr [rsp + 0x78]
0452931f 4883c450                 add rsp, 0x50
04529323 415e                     pop r14
04529325 5f                       pop rdi
04529326 5e                       pop rsi
04529327 c3                       ret
04529328 488d0d714f6e00           lea rcx, [rip + 0x6e4f71]
0452932f e88c1ae4fb               call 0x36adc0
04529334 33d2                     xor edx, edx
04529336 488bc8                   mov rcx, rax
04529339 e83203e4fb               call 0x369670
0452933e 33d2                     xor edx, edx
04529340 488bcf                   mov rcx, rdi
04529343 e8                       .byte 0xe8
