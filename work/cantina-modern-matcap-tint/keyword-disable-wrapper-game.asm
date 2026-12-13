04528ff0 4053                     push rbx
04528ff2 56                       push rsi
04528ff3 57                       push rdi
04528ff4 4156                     push r14
04528ff6 4883ec58                 sub rsp, 0x58
04528ffa 488bf2                   mov rsi, rdx
04528ffd 488bf9                   mov rdi, rcx
04529000 803d1eb85f0100           cmp byte ptr [rip + 0x15fb81e], 0
04529007 754b                     jne 0x4529054
04529009 488d0d00413101           lea rcx, [rip + 0x1314100]
04529010 e8bb7fe3fb               call 0x360fd0
04529015 f0830c2400               lock or dword ptr [rsp], 0
0452901a 488d0de74e3901           lea rcx, [rip + 0x1394ee7]
04529021 e8aa7fe3fb               call 0x360fd0
04529026 f0830c2400               lock or dword ptr [rsp], 0
0452902b 488d0d7ef93601           lea rcx, [rip + 0x136f97e]
04529032 e8997fe3fb               call 0x360fd0
04529037 f0830c2400               lock or dword ptr [rsp], 0
0452903c 488d0d557c3601           lea rcx, [rip + 0x1367c55]
04529043 e8887fe3fb               call 0x360fd0
04529048 f0830c2400               lock or dword ptr [rsp], 0
0452904d c605d1b75f0101           mov byte ptr [rip + 0x15fb7d1], 1
04529054 33db                     xor ebx, ebx
04529056 48899c2480000000         mov qword ptr [rsp + 0x80], rbx
0452905e 0f57c0                   xorps xmm0, xmm0
04529061 0f11442430               movups xmmword ptr [rsp + 0x30], xmm0
04529066 48895c2440               mov qword ptr [rsp + 0x40], rbx
0452906b 488d842480000000         lea rax, [rsp + 0x80]
04529073 4889442448               mov qword ptr [rsp + 0x48], rax
04529078 4885ff                   test rdi, rdi
0452907b 0f8404010000             je 0x4529185
04529081 4c8b7710                 mov r14, qword ptr [rdi + 0x10]
04529085 4d85f6                   test r14, r14
04529088 0f84ed000000             je 0x452917b
0452908e 4885f6                   test rsi, rsi
04529091 7461                     je 0x45290f4
04529093 395e10                   cmp dword ptr [rsi + 0x10], ebx
04529096 751b                     jne 0x45290b3
04529098 48895c2438               mov qword ptr [rsp + 0x38], rbx
0452909d 48c744243001000000       mov qword ptr [rsp + 0x30], 1
045290a6 0f28442430               movaps xmm0, xmmword ptr [rsp + 0x30]
045290ab 660f7f442430             movdqa xmmword ptr [rsp + 0x30], xmm0
045290b1 eb46                     jmp 0x45290f9
045290b3 803d6cf75d0100           cmp byte ptr [rip + 0x15df76c], 0
045290ba 7518                     jne 0x45290d4
045290bc 488d0d7dc93d01           lea rcx, [rip + 0x13dc97d]
045290c3 e8087fe3fb               call 0x360fd0
045290c8 f0830c2400               lock or dword ptr [rsp], 0
045290cd c60552f75d0101           mov byte ptr [rip + 0x15df752], 1
045290d4 8b4e10                   mov ecx, dword ptr [rsi + 0x10]
045290d7 488d4614                 lea rax, [rsi + 0x14]
045290db 85c9                     test ecx, ecx
045290dd 480f44c3                 cmove rax, rbx
045290e1 4889842480000000         mov qword ptr [rsp + 0x80], rax
045290e9 4889442430               mov qword ptr [rsp + 0x30], rax
045290ee 894c2438                 mov dword ptr [rsp + 0x38], ecx
045290f2 eb05                     jmp 0x45290f9
045290f4 0f11442430               movups xmmword ptr [rsp + 0x30], xmm0
045290f9 488b0d084e3901           mov rcx, qword ptr [rip + 0x1394e08]
04529100 83b9e400000000           cmp dword ptr [rcx + 0xe4], 0
04529107 7505                     jne 0x452910e
04529109 e8b23de3fb               call 0x35cec0
0452910e 488b0573b75f01           mov rax, qword ptr [rip + 0x15fb773]
04529115 4885c0                   test rax, rax
04529118 7518                     jne 0x4529132
0452911a 488d0d1f4f6e00           lea rcx, [rip + 0x6e4f1f]
04529121 e82a1ee4fb               call 0x36af50
04529126 4885c0                   test rax, rax
04529129 743a                     je 0x4529165
0452912b 48890556b75f01           mov qword ptr [rip + 0x15fb756], rax
04529132 488d542430               lea rdx, [rsp + 0x30]
04529137 498bce                   mov rcx, r14
0452913a ffd0                     call rax
0452913c 90                       nop
0452913d 48899c2480000000         mov qword ptr [rsp + 0x80], rbx
04529145 eb14                     jmp 0x452915b
04529147 33db                     xor ebx, ebx
04529149 48899c2480000000         mov qword ptr [rsp + 0x80], rbx
04529151 488b4c2440               mov rcx, qword ptr [rsp + 0x40]
04529156 4885c9                   test rcx, rcx
04529159 7530                     jne 0x452918b
0452915b 4883c458                 add rsp, 0x58
0452915f 415e                     pop r14
04529161 5f                       pop rdi
04529162 5e                       pop rsi
04529163 5b                       pop rbx
04529164 c3                       ret
04529165 488d0dd44e6e00           lea rcx, [rip + 0x6e4ed4]
0452916c e84f1ce4fb               call 0x36adc0
04529171 33d2                     xor edx, edx
04529173 488bc8                   mov rcx, rax
04529176 e8f504e4fb               call 0x369670
0452917b 33d2                     xor edx, edx
0452917d 488bcf                   mov rcx, rdi
04529180 e8fbe70400               call 0x4577980
04529185 e8b6c8e2fb               call 0x355a40
0452918a 90                       nop
0452918b e8a0c8e2fb               call 0x355a30
04529190 cc                       int3
04529191 cc                       int3
04529192 cc                       int3
04529193 cc                       int3
