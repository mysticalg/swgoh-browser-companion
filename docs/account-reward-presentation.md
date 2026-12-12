# Confirmed account reward presentation

Item and character-shard gains use the existing portrait delta anchor. Up to three icons and positive quantities display together, with subsequent items queued per account. Existing currency/energy delta indicators are retained. Only successful confirmed reward log entries are eligible: inventory baselines and unverified previews never create mission loot. Receipt proofs deduplicate replay, with bounded persisted proof history and a two-minute display expiry. First-load retained logs establish a silent baseline.

The live output renders reward icons followed by ×quantity. Names remain in title and accessibility text; unknown icons show an explicit question mark. Repeated identities combine within a single row, deduplicating matching receipt proofs.

Inspect now occupies header space only. Resource rows use the full card width in three columns. Complete numeric balances retain thousands separators and can wrap instead of truncating.

Validation: 12 focused queue/log tests passed; mocked seven-account full-app browser checks at widths 1920, 1280, 820 and 390 passed. Confirmed account scoping, three-then-two queued gains, expiry, known shard/gear icons, unknown-icon fallback, compact log labels, three columns and untruncated 22,200,000 / 120,000,000,000 balances. No page errors or mutations occurred. This test does not claim live reward receipt coverage beyond the existing feed.
