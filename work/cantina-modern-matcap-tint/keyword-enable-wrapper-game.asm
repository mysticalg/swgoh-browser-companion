04528e40 4053                     push rbx
04528e42 56                       push rsi
04528e43 57                       push rdi
04528e44 4156                     push r14
04528e46 4883ec58                 sub rsp, 0x58
04528e4a 488bf2                   mov rsi, rdx
04528e4d 488bf9                   mov rdi, rcx
04528e50 803dcdb95f0100           cmp byte ptr [rip + 0x15fb9cd], 0
04528e57 754b                     jne 0x4528ea4
04528e59 488d0db0423101           lea rcx, [rip + 0x13142b0]
04528e60 e86b81e3fb               call 0x360fd0
04528e65 f0830c2400               lock or dword ptr [rsp], 0
04528e6a 488d0d97503901           lea rcx, [rip + 0x1395097]
04528e71 e85a81e3fb               call 0x360fd0
04528e76 f0830c2400               lock or dword ptr [rsp], 0
04528e7b 488d0d2efb3601           lea rcx, [rip + 0x136fb2e]
04528e82 e84981e3fb               call 0x360fd0
04528e87 f0830c2400               lock or dword ptr [rsp], 0
04528e8c 488d0d057e3601           lea rcx, [rip + 0x1367e05]
04528e93 e83881e3fb               call 0x360fd0
04528e98 f0830c2400               lock or dword ptr [rsp], 0
04528e9d c60580b95f0101           mov byte ptr [rip + 0x15fb980], 1
04528ea4 33db                     xor ebx, ebx
04528ea6 48899c2480000000         mov qword ptr [rsp + 0x80], rbx
04528eae 0f57c0                   xorps xmm0, xmm0
04528eb1 0f11442430               movups xmmword ptr [rsp + 0x30], xmm0
04528eb6 48895c2440               mov qword ptr [rsp + 0x40], rbx
04528ebb 488d842480000000         lea rax, [rsp + 0x80]
04528ec3 4889442448               mov qword ptr [rsp + 0x48], rax
04528ec8 4885ff                   test rdi, rdi
04528ecb 0f8404010000             je 0x4528fd5
04528ed1 4c8b7710                 mov r14, qword ptr [rdi + 0x10]
04528ed5 4d85f6                   test r14, r14
04528ed8 0f84ed000000             je 0x4528fcb
04528ede 4885f6                   test rsi, rsi
04528ee1 7461                     je 0x4528f44
04528ee3 395e10                   cmp dword ptr [rsi + 0x10], ebx
04528ee6 751b                     jne 0x4528f03
04528ee8 48895c2438               mov qword ptr [rsp + 0x38], rbx
04528eed 48c744243001000000       mov qword ptr [rsp + 0x30], 1
04528ef6 0f28442430               movaps xmm0, xmmword ptr [rsp + 0x30]
04528efb 660f7f442430             movdqa xmmword ptr [rsp + 0x30], xmm0
04528f01 eb46                     jmp 0x4528f49
04528f03 803d1cf95d0100           cmp byte ptr [rip + 0x15df91c], 0
04528f0a 7518                     jne 0x4528f24
04528f0c 488d0d2dcb3d01           lea rcx, [rip + 0x13dcb2d]
04528f13 e8b880e3fb               call 0x360fd0
04528f18 f0830c2400               lock or dword ptr [rsp], 0
04528f1d c60502f95d0101           mov byte ptr [rip + 0x15df902], 1
04528f24 8b4e10                   mov ecx, dword ptr [rsi + 0x10]
04528f27 488d4614                 lea rax, [rsi + 0x14]
04528f2b 85c9                     test ecx, ecx
04528f2d 480f44c3                 cmove rax, rbx
04528f31 4889842480000000         mov qword ptr [rsp + 0x80], rax
04528f39 4889442430               mov qword ptr [rsp + 0x30], rax
04528f3e 894c2438                 mov dword ptr [rsp + 0x38], ecx
04528f42 eb05                     jmp 0x4528f49
04528f44 0f11442430               movups xmmword ptr [rsp + 0x30], xmm0
04528f49 488b0db84f3901           mov rcx, qword ptr [rip + 0x1394fb8]
04528f50 83b9e400000000           cmp dword ptr [rcx + 0xe4], 0
04528f57 7505                     jne 0x4528f5e
04528f59 e8623fe3fb               call 0x35cec0
04528f5e 488b051bb95f01           mov rax, qword ptr [rip + 0x15fb91b]
04528f65 4885c0                   test rax, rax
04528f68 7518                     jne 0x4528f82
04528f6a 488d0d3f516e00           lea rcx, [rip + 0x6e513f]
04528f71 e8da1fe4fb               call 0x36af50
04528f76 4885c0                   test rax, rax
04528f79 743a                     je 0x4528fb5
04528f7b 488905feb85f01           mov qword ptr [rip + 0x15fb8fe], rax
04528f82 488d542430               lea rdx, [rsp + 0x30]
04528f87 498bce                   mov rcx, r14
04528f8a ffd0                     call rax
04528f8c 90                       nop
04528f8d 48899c2480000000         mov qword ptr [rsp + 0x80], rbx
04528f95 eb14                     jmp 0x4528fab
04528f97 33db                     xor ebx, ebx
04528f99 48899c2480000000         mov qword ptr [rsp + 0x80], rbx
04528fa1 488b4c2440               mov rcx, qword ptr [rsp + 0x40]
04528fa6 4885c9                   test rcx, rcx
04528fa9 7530                     jne 0x4528fdb
04528fab 4883c458                 add rsp, 0x58
04528faf 415e                     pop r14
04528fb1 5f                       pop rdi
04528fb2 5e                       pop rsi
04528fb3 5b                       pop rbx
04528fb4 c3                       ret
04528fb5 488d0df4506e00           lea rcx, [rip + 0x6e50f4]
04528fbc e8ff1de4fb               call 0x36adc0
04528fc1 33d2                     xor edx, edx
04528fc3 488bc8                   mov rcx, rax
04528fc6 e8a506e4fb               call 0x369670
04528fcb 33d2                     xor edx, edx
04528fcd 488bcf                   mov rcx, rdi
04528fd0 e8abe90400               call 0x4577980
04528fd5 e866cae2fb               call 0x355a40
04528fda 90                       nop
04528fdb e850cae2fb               call 0x355a30
04528fe0 cc                       int3
04528fe1 cc                       int3
04528fe2 cc                       int3
04528fe3 cc                       int3
