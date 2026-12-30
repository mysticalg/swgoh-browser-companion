# Automatic tutorial completion

The account-specific setting completes onboarding before Smart Complete, quest
completion or campaign progression creates its snapshot owner. Completed
accounts add no skip requests or account reads.

The new-account default enables this setting for newly linked accounts and
completes their introduction during linking. Fresh imported accounts also get
it on their first Smart run. An explicit per-account opt-out is preserved.
Existing mature saved accounts are left alone. Preferences are stored in the
private runtime directory and survive helper restarts.

The helper calls the game's `PlayerRpc.SkipTutorial` with an empty request,
then checks a fresh saved account. Both the character onboarding flag and a
starter roster are required. Active `ContextualMessageGroup.IsFtue` messages
are dismissed through `DismissContextualMessage`; ordinary announcements,
offers and rewards are preserved. Each dismissal is checked against saved state.

Pending writes are recorded atomically before dispatch. Ambiguous requests are
not replayed. Known rejection and unchanged state pause identical requests.
An account with a completed flag but no starter units is reported as incomplete.
The initial snapshot seed is refreshed after onboarding, before the selected job.

The pinned 0.41.1 `IPlayerRpc` exposes both methods. SkipTutorial request and
response have no payload fields; DismissContextualMessageRequest contains Id.
InitialDataResponse field 17 contains contextual groups; IsFtue is tag 8.
Player field 1 is the character onboarding flag. Tests use offline native-shaped
replies, including the complete new-link and Smart preflight paths.

Live validation on Mol Eliza (986464787): after reconnecting its expired saved
session, one native skip advanced level 1 to level 2, supplied Jedi Knight Anakin
and Ahsoka Tano, saved onboarding completion, and left zero tutorial messages.
No crystals were spent. Reopen the official game once to load the updated save.
