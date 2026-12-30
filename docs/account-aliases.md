# Editable account aliases

The Connection view's Transfer account list displays each original player name
with its private alias beside it, and the ally code below. Edit alias accepts a Gmail
address or another label. Saving an empty value removes the override. The same
label appears beside the player name in account selectors, account cards and the selected heading.

Aliases are keyed by exact ally code and stored in account-aliases-v1.json in
the private runtime data directory. They survive browser/helper restarts and
are independent of game names, saved sign-ins and imported checklist names.
The existing name-and-ally-code export format stays compatible.

The authenticated /api/account-aliases endpoint updates only that local JSON
file, including while an unrelated game job runs. It validates saved-account
identity, origin, nonce, type and length. Writes are atomic and serialized;
corrupt existing data is preserved. Addresses never enter frontend assets,
source fixtures, operation messages or account RPCs. Privacy mode hides labels
and closes/clears editors, including one that was open when it was enabled.

The editor is retained across status polling, preserving unsaved drafts and
focus. Offline tests cover storage, validation, concurrent saves, authenticated
handlers and privacy behavior. The browser fixture exercises the actual Transfer
account list with all requests mocked, including an edit during a busy status.
