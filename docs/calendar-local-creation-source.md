An accepted inventory delta can introduce a login calendar that was absent
from the first account snapshot. Native `InventoryDeltaHelper.ApplyToDomain`
at `187FC80` handles segment field26 by translating each `DailyLoginUpdate`
and calling `PlayerDomainController.AddOrUpdateDailyLogin` at `1974490`.
That controller inserts a missing calendar or replaces an existing one.

`DailyLoginTranslator.Translate(DailyLoginUpdate)` at `15BFDF0` looks up the
definition using update ID1, creates a new object, copies its title/message,
category and ordered reward objects, and copies the returned status. Public
`GameDataResponse` field4013 supplies those definitions. Both current audited
u2 segments contain the same333 full definition rows; the source/container
hashes and wire field maps are in `helper/calendar-catalogue-source.json`.

Definition factory `15BF470` converts each reward through `BucketItemDO`'s
factory. Full account translator `15BFAF0` uses that same conversion. Keeping
each public reward's original protobuf bytes therefore preserves all its
fields and order without allocating items or awarding anything locally.
The factory does not fill monthly calendars with default rewards.

Update fields2/3 map to full-calendar fields3/4 as milliseconds; both native
translators divide these inputs by1000. LastClaimed maps5→6 unchanged. Index,
claimed status and claimed-day bitmask map4→5,6→8,7→19. The update translator
does not assign an expiry requirement; its public expiry duration never
replaces the actual returned times. `CommonInit` at `15C0140` obtains other
calendar behavior from the same definition in both translation paths.

Existing calendar updates retain their old metadata behavior. A missing
definition or unsupported new update still ends local mutation planning and
uses the run's final snapshot. It does not retry the accepted purchase.
Offline regressions cover the accepted credit purchase, returned calendar
and rewards, exact two-snapshot ownership, preserved old rows, and refusal
to continue after an unknown calendar. They do not establish a live repair.
