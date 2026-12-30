"""Copy verified event SIM eligibility for matching installed mission definitions only.

Use campaign.json.br from swgoh-utils/gamedata at commit
9cf85f6d411e033cbc91450fbb63afe16c3dc9dc. Brotli is needed only at build time.
"""
import argparse
import gzip
import hashlib
import json
from pathlib import Path

import brotli

HELPER = Path(__file__).resolve().parents[1] / "helper"
SOURCE = "4664b6e98cb90a6461f3c501f7f3c7ca5e2cdc1cd69fdb0eef81a1bfda080291"
PIN = "9cf85f6d411e033cbc91450fbb63afe16c3dc9dc"
KEY = ("campaign", "map", "node", "difficulty", "mission")


def build(path):
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != SOURCE:
        raise ValueError("Unexpected campaign snapshot")
    source = json.loads(brotli.decompress(raw))
    with gzip.open(HELPER / "activity-catalogue.json.gz", "rt", encoding="utf8") as f:
        local = {tuple(r[k] for k in KEY): r for r in json.load(f)["missions"]}
    flags = {}
    for campaign in source["data"]:
        if campaign["id"] not in ("EVENTS", "SHIP_EVENTS"):
            continue
        for group in campaign["campaignMap"]:
            for difficulty in group["campaignNodeDifficultyGroup"]:
                for node in difficulty["campaignNode"]:
                    for tier in node["campaignNodeMission"]:
                        key = (campaign["id"], group["id"], node["id"],
                               difficulty["campaignNodeDifficulty"], tier["id"])
                        row = local.get(key)
                        if not row or tier["grindEnabled"] is not True:
                            continue
                        cap = tier["dailyBattleCapKey"] or node.get("dailyBattleCapKey") or ""
                        if (tier["conditionalEntryCostOverride"] or row["conditionalCost"]
                                or tier["activateCost"] or tier["simmableOverrideEnabled"]
                                or tier["entryCostRequirement"] != row["cost"] or cap != row["cap"]
                                or tier["shortNameKey"] != row["nameKey"] or tier["descKey"] != row["descKey"]
                                or tier["cooldownKey"] != row["cooldown"] or tier["cooldownConditionalOverrideKey"]):
                            raise ValueError(f"Mission changed: {key}")
                        flags[":".join(map(str, key))] = dict(cap=cap, cost=row["cost"],
                                                            cooldown=row["cooldown"], descKey=row["descKey"])
    return dict(version=source["version"], source=PIN, missions=flags)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("campaign", type=Path)
    parser.add_argument("--out", type=Path, default=HELPER / "event-sim-tiers.json.gz")
    args = parser.parse_args()
    data = build(args.campaign)
    content = json.dumps(data, sort_keys=True, separators=(",", ":")).encode()
    args.out.write_bytes(gzip.compress(content, compresslevel=9, mtime=0))
    print(f"{len(data['missions'])} matching event tiers. {args.out.stat().st_size} bytes.")
