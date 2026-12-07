# Native recent damage/recovery keys

The exact damage key is `RECENT_DAMAGE_VALUE`; this was recovered from the
installed original build0.41.1 without opening the game or accessing an account.

GameConstants constructor1258150 (length9912) contains:

```
125B841 mov rax, [rip + 45FB748]   ; metadata slot5856F90
125B848 mov [rdi + 278], rax      ; BlackboardRecentDamageContextValue
125B84F mov rax, [rip + 45FB702]   ; metadata slot5856F58
125B856 mov [rdi + 280], rax      ; BlackboardRecentRecoverContextValue
```

The first slot's encoded metadata reference isA0007AA7. In the version39
string-literal table this selects index15699, whose UTF-8 value is
`RECENT_DAMAGE_VALUE`. The adjacent slotA0007AA9 selects index15700,
`RECENT_RECOVER_VALUE`, independently matching the previously captured live
recovery constant. These are direct constructor-to-field assignments, not
inferences from parallel names.

Original GameAssembly SHA256:
be3cbbec7621fce09027959e369143eaefd30fe4e237dcbc2b1fe0c588168aa6.

Damage handling updates source and victim independently: source recent damage
is set to requested integer HP damage plus requested integer protection damage
after UpdateHealth and before DEAL_DAMAGE58. Victim recent damage is set later,
after death callbacks and RECEIVE_CRIT9, before RECEIVE_DAMAGE13. The source
and victim may be the same unit for unflagged triggered Thermal Detonator
damage, so the timing of each overwrite matters.
