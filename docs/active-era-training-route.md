# Active Era training route

The full C3pee0 run attempted `UnitRpc.TrainUnit` for Moroff's displayed normal level49. The server explicitly returned32 (`RECORDNOTFOUND`), without accepting the upgrade. Moroff is listed in the current native Era's `eraUnitId` collection and uses the separate `SagaRpc.LevelUpEraUnit` recipe path already supported by the helper.

Legacy upgrade quotes now omit normal training for units belonging to the currently active Era. The rule uses the held Era ID, its verified schedule and its declared unit collection. Ordinary units and units outside that active Era retain their existing training path. No rejection is ignored, no failed request is retried, and no local training result is invented. Regressions confirm that active Moroff cannot produce a normal training request while ordinary Luke and inactive-Era cases remain eligible.
