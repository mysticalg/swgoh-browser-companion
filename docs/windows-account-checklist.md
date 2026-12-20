# Transfer an account list between Windows PCs

In a local Companion with this feature installed, open the account panel and select **Connection**. You can also open [the transfer checklist](http://127.0.0.1:5185/#account-transfer) while the helper is running.

1. On the source PC, select **Export list**. The JSON file contains only display names and nine-digit ally codes for accounts saved there. Legacy entries without an ally code cannot be matched. Keep the file private.
2. On the destination PC, select **Import list** and choose the file. Import merges entries by ally code. A repeated import keeps the existing name. No existing sign-in is replaced.
3. For each account marked **Needs sign-in**, open that account in the official game on the destination PC. Check the active player, then select **Link running game**. This uses the normal link button for the active game. Check the matching row before switching accounts.

**Saved here** means the ally code is already listed on this PC. It does not check session expiry. Refresh an expired session through the normal sign-in flow.

**Clear checklist** removes only the imported names and codes. The checklist is stored in the local Companion data directory outside the served web root. It does not read or copy sign-in tokens, claim rewards, or run account jobs.
