# Renewing one private companion session

The hosted Linux companion can validate an imported game session but cannot read the native game on a Windows desktop. Rechecking an expired saved credential does not acquire a replacement. The initial migration importer deliberately cannot overwrite an already migrated vault.

`tools/prepare_private_session_renewal.py` captures the running Windows game through the existing read-only Reader, requires a stopped local helper, validates IsSessionActive and the exact requested ally code AND display name, projects only endpoint/authid/token, and seals the record using the already pinned server public migration key. It writes no plaintext credential file and never starts a task. Its target JSON and encrypted output belong in ignored private work/storage, never frontend assets or a public repository.

The controlled owner transfer imports only that sealed target through the existing private SSH route. It rechecks server idle state and exact account identity, verifies the fresh session with authoritative read-only game calls, atomically saves that single encrypted vault entry, verifies the stored session again, and proves the other seven entries unchanged. It retains an encrypted rollback copy outside webroot and does not restart the helper or rerun a failed activity. No hosting address or secret is needed in source.

This is an owner-assisted renewal tool, **not a completed self-service browser-to-Windows bridge**. The hosted Link action still cannot directly inspect a PC game. Future frontend/endpoint/launcher integration must retain explicit user initiation, exact account matching, encrypted transfer and ordinary job guards.

Validation: four deterministic capture tests cover canonical field projection, wrong-account rejection, inactive rejection and missing game sessions. The actual requested account was renewed and independently revalidated on the private server; all eight saved accounts and the other seven encrypted file hashes were preserved.
