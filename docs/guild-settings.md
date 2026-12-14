# Guild settings editor

Connect the saved guild-leader account, then open its account details. The
Guild settings panel loads the native title, description, entry level and
current membership role. Leaders can edit those three fields; other members
get a read-only role message.

The helper uses `GuildRpc.GetGuild`, identifies the member by the held native
player ID (`InitialData` field 1 / `GuildMember.player_id` field 1), sends one
`GuildRpc.UpdateGuild` profile patch, then reads the Guild again to confirm
the requested values. An unconfirmed/rejected update is reported without
replaying it. Native server rules still determine which changes are accepted.

GET/POST `/api/guild/settings` use the selected connected account. They refuse
while another account activity is running. The browser rechecks the selected
account and idle state before saving, and POST uses the existing companion
nonce/origin checks. This feature does not link accounts or change a guild
until the user submits the form.

Validation: Guild backend tests cover settings, exact membership, duplicate
display names, native profile encoding and failed confirmation. The actual
editor form check is `node tools/check_guild_settings.mjs`, with injected
responses and zero game requests. No live Guild title/description/entry-level
edit was made to validate this commit.
