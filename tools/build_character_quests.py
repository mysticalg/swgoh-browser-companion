"""Build only the two missing Rogue One character lines from the pinned public snapshot.

Run python tools/build_character_quests.py <folder> with the three files below
from https://github.com/swgoh-utils/gamedata/tree/9cf85f6d411e033cbc91450fbb63afe16c3dc9dc.
Brotli is needed only at build time. No account/session data is read.
"""
import argparse
import gzip
import hashlib
import json
from pathlib import Path

import brotli

PIN = "9cf85f6d411e033cbc91450fbb63afe16c3dc9dc"
FILES = {
    "challenge.json": "cb3cd50d9c5270fb2f7a5b0875473d8d2571b9a196bf49cc6a00e5db26be405d",
    "episodeDefinition.json": "b47021ed2ebc6467fc5d719abbe921df5f79eba64bcb4e658afcd415cb7eda6c",
    "Loc_ENG_US.txt.json.br": "aa9675a6bd7dc54ad671d9ba535ff8abe65182ebd57a757757d978563ab1ff02",
}


def build(folder):
    def load(name):
        raw = (folder / name).read_bytes()
        if hashlib.sha256(raw).hexdigest() != FILES[name]:
            raise ValueError(f"Unexpected public source file {name}")
        return json.loads(brotli.decompress(raw) if name.endswith(".br") else raw)

    source = load("challenge.json")
    episodes = load("episodeDefinition.json")
    labels = load("Loc_ENG_US.txt.json.br")["data"]
    if source["version"] != episodes["version"]:
        raise ValueError("Mismatched game data")
    episode = next(e for e in episodes["data"] if e["id"] == "era11_rogueone_ep2")
    challenges = {q["id"]: q for q in source["data"]}
    rows, localizations, lines = {}, {}, []
    for line in episode["characterQuestLine"]:
        base = line["unitId"]
        if base not in {"GENERALMERRICK", "GENERALDRAVEN"}:
            raise ValueError(base)
        result = {k: line[k] for k in ("unitId", "startTime", "endTime", "titleKey")}
        localizations[line["titleKey"]] = labels[line["titleKey"]]
        result["characterQuestBlock"] = []
        for block in line["characterQuestBlock"]:
            title = block["title"]
            localizations[title] = labels[title]
            result["characterQuestBlock"].append({k: block[k] for k in
                ("id", "title", "questPreview", "headlineQuestCompleteRequirement")})
            for entry in block["questPreview"]:
                key = entry["challengeId"]
                q = challenges[key]
                gate = q["claimRequirement"]
                item, = gate["requirementItem"]
                if (q["type"] != 8 or q["claimType"] != 1 or q["claimDisabled"]
                        or q["task"] or q["viewRequirement"] or key in rows
                        or item["type"] != 115 or item["id"] != base or item["negate"]
                        or item["value"] <= 0 or gate["evalType"] != 1):
                    raise ValueError(f"Unexpected challenge shape for {key}")
                rows[key] = {k: q[k] for k in ("type", "claimType", "nameKey", "descKey",
                    "task", "claimDisabled", "claimRequirement", "actionLinkDef", "reward")}
                for loc in (q["nameKey"], q["descKey"], gate["descKey"]):
                    localizations[loc] = labels[loc].replace("[c]", "").replace("[/c]", "")
        lines.append(result)
    if len(rows) != 56:
        raise ValueError("Missing character challenges")
    return dict(source=PIN, version=source["version"], episode=episode["id"],
                lines=lines, challenges=rows, labels=localizations)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("--out", type=Path, default=Path(__file__).resolve().parents[1] /
                        "helper" / "character-quests.json.gz")
    args = parser.parse_args()
    data = build(args.source)
    raw = json.dumps(data, sort_keys=True, separators=(",", ":")).encode("utf-8")
    args.out.write_bytes(gzip.compress(raw, compresslevel=9, mtime=0))
    print(f"{len(data['challenges'])} challenges. {args.out.stat().st_size} bytes.")
