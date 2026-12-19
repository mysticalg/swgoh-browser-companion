0064f130 4057                     push rdi
0064f132 4883ec20                 sub rsp, 0x20
0064f136 8b1598d7b701             mov edx, dword ptr [rip + 0x1b7d798]
0064f13c 65488b042558000000       mov rax, qword ptr gs:[0x58]
0064f145 bf1c000000               mov edi, 0x1c
0064f14a 488b04d0                 mov rax, qword ptr [rax + rdx*8]
0064f14e 8b0407                   mov eax, dword ptr [rdi + rax]
0064f151 3905ad91c801             cmp dword ptr [rip + 0x1c891ad], eax
0064f157 7f2e                     jg 0x64f187
0064f159 8b0d75d7b701             mov ecx, dword ptr [rip + 0x1b7d775]
0064f15f 65488b042558000000       mov rax, qword ptr gs:[0x58]
0064f168 488b04c8                 mov rax, qword ptr [rax + rcx*8]
0064f16c 8b0407                   mov eax, dword ptr [rdi + rax]
0064f16f 39059791c801             cmp dword ptr [rip + 0x1c89197], eax
0064f175 7f45                     jg 0x64f1bc
0064f177 803d9291c80100           cmp byte ptr [rip + 0x1c89192], 0
0064f17e 0f95c0                   setne al
0064f181 4883c420                 add rsp, 0x20
0064f185 5f                       pop rdi
0064f186 c3                       ret
0064f187 488d0d7691c801           lea rcx, [rip + 0x1c89176]
0064f18e e81d175b01               call 0x1c008b0
0064f193 833d6a91c801ff           cmp dword ptr [rip + 0x1c8916a], -1
0064f19a 75bd                     jne 0x64f159
0064f19c 488d0d7d0cb101           lea rcx, [rip + 0x1b10c7d]
0064f1a3 e8a83debff               call 0x502f50
0064f1a8 488d0d5591c801           lea rcx, [rip + 0x1c89155]
0064f1af 88055391c801             mov byte ptr [rip + 0x1c89153], al
0064f1b5 e88a165b01               call 0x1c00844
0064f1ba eb9d                     jmp 0x64f159
0064f1bc 488d0d4991c801           lea rcx, [rip + 0x1c89149]
0064f1c3 e8e8165b01               call 0x1c008b0
0064f1c8 833d3d91c801ff           cmp dword ptr [rip + 0x1c8913d], -1
0064f1cf 75a6                     jne 0x64f177
0064f1d1 0fb6053091c801           movzx eax, byte ptr [rip + 0x1c89130]
0064f1d8 488d0d2d91c801           lea rcx, [rip + 0x1c8912d]
0064f1df 88052b91c801             mov byte ptr [rip + 0x1c8912b], al
0064f1e5 e85a165b01               call 0x1c00844
0064f1ea eb8b                     jmp 0x64f177
