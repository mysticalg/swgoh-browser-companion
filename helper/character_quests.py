"""Character quest supplements. Only server progress grants a task or a claim."""
import gzip
import json
from pathlib import Path

from protocol import decode, first, text

try:
    with gzip.open(Path(__file__).with_name("character-quests.json.gz"), "rt", encoding="utf8") as source:
        DATA = json.load(source)
except FileNotFoundError:
    # A helper installed without the optional data can still show its base catalogue.
    DATA = {}

CHALLENGES = DATA.get("challenges", {})
LABELS = DATA.get("labels", {})
INDEX = {}
for line in DATA.get("lines", []):
    for chapter, block in enumerate(line["characterQuestBlock"], 1):
        for position, preview in enumerate(block["questPreview"], 1):
            INDEX[preview["challengeId"]] = dict(
                base=line["unitId"], name=LABELS[line["titleKey"]],
                start=max(int(line["startTime"]), int(preview["unlockTime"])),
                end=int(line["endTime"]), chapter=chapter, title=LABELS[block["title"]],
                blockId=block["id"], position=position, count=len(block["questPreview"]),
            )


def in_window(info, now):
    return info["start"] <= now * 1000 < info["end"]


def episode_id(initial):
    return text(decode(first(initial, 83, b"")), 1)


def applies(info, episode, now):
    return episode == DATA.get("episode") and in_window(info, now)


def update_episode(episodes):
    for episode in episodes:
        if episode.get("id") == DATA.get("episode") and not episode.get("characterQuestLine"):
            episode["characterQuestLine"] = DATA.get("lines", [])


def active_blocks(definition, now):
    """Return active, fully released lines only. Claims still need confirmed quest IDs."""
    for line in definition.get("characterQuestLine", []):
        if not int(line["startTime"]) <= now * 1000 < int(line["endTime"]):
            continue
        for block in line["characterQuestBlock"]:
            if all(int(p["unlockTime"]) <= now * 1000 for p in block["questPreview"]):
                yield block


def decorate(row, info, collected):
    unit = info["base"]
    have = collected.get(unit, 0)
    row["characterQuest"] = {k: info[k] for k in
        ("base", "name", "title", "blockId", "chapter", "position", "count")}
    row["name"] = info["name"] + " \u00b7 " + info["title"]
    rewards = CHALLENGES[row["id"]].get("reward", [])
    row["rewards"] = [dict(name="Episode Points", quantity=r["minQuantity"])
                      for r in rewards if r.get("type") == 31 and r.get("minQuantity", 0) > 0
                      and r["minQuantity"] == r.get("maxQuantity")]
    for gate in row["shardRequirements"]:
        if gate["base"] == unit:
            gate.update(name=info["name"], collected=have, missing=max(0, gate["quantity"] - have))


def summaries(rows):
    """Roll up observed counters only, keeping completion and claim gates independent."""
    groups = {}
    for row in rows:
        info = row.get("characterQuest")
        if not info or row.get("passGated"):
            continue
        unit = info["base"]
        gate = next((g for g in row.get("shardRequirements", []) if g["base"] == unit), None)
        if gate is None:
            continue
        report = groups.setdefault(unit, dict(base=unit, name=info["name"], total=0,
            progressComplete=0, claimed=0, ready=0, shardLocked=0, completedLocked=0,
            collected=gate["collected"], nextGate=None))
        report["total"] += 1
        report["progressComplete"] += bool(row.get("progressComplete") or row.get("claimed"))
        report["claimed"] += bool(row.get("claimed"))
        report["ready"] += bool(row.get("ready"))
        if not row.get("claimed") and gate["missing"] > 0:
            report["shardLocked"] += 1
            report["completedLocked"] += bool(row.get("progressComplete"))
            report["nextGate"] = min(gate["quantity"], report["nextGate"] or gate["quantity"])
    return list(groups.values())
