"""Counter and reward regressions for the December Rogue One character quests."""
import sys
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "helper"))
import character_quests as cq
import free_rewards
import objectives
import questcombat
import questera
import smart_snapshot
from protocol import field

NOW = 1797739069
BASE = "GENERALMERRICK"
KEYS = {m["claimRequirement"]["requirementItem"][0]["value"]: k
        for k, m in cq.CHALLENGES.items() if cq.INDEX[k]["base"] == BASE}


def state(shards=65, counters=None, episode=None):
    inventory = field(1, field(1, "sample") + field(2, BASE + ":THREE_STAR") + field(8, 3))
    inventory += field(5, field(1, "unitshard_" + BASE) + field(2, shards - 50))
    progress = []
    for gate, (value, target, claimed) in (counters or {}).items():
        progress.append(field(1, KEYS[gate]) + field(2, value) + field(3, target) + field(4, int(claimed)))
    return {83: [field(1, episode or cq.DATA["episode"])], 5: [inventory], 21: progress}


def claims(initial, now=NOW):
    return [a for a in free_rewards.plan(initial, now)
            if a["key"].startswith(("objective:", "headline:"))]


def test_character_quests_require_actual_progress_and_the_correct_window():
    assert len(KEYS) == 28 and len(cq.CHALLENGES) == 56
    assert objectives.overview(state(), NOW) == []
    initial = state(130, {130: (26, 26, False)})
    wrong = state(130, {130: (26, 26, False)}, "other")
    assert not objectives.overview(wrong, NOW) and not claims(wrong)
    for now in (1797361199, 1798570800):
        assert not objectives.overview(initial, now) and not claims(initial, now)
    future = next(k for k, m in cq.INDEX.items() if m["base"] == "GENERALDRAVEN")
    initial[21].append(field(1, future) + field(3, 3))
    assert [q["id"] for q in objectives.overview(initial, NOW)] == [KEYS[130]]
    assert [q["id"] for q in objectives.overview(initial, 1798570800)] == [future]
    initial[21][0] += field(5, (NOW - 1) * 1000)
    assert not objectives.overview(initial, NOW) and not claims(initial)


def test_level_complete_while_reward_is_locked_is_never_spent_or_claimed_again():
    initial = state(65, {110: (3, 10, False), 130: (26, 26, False)})
    defense, level = objectives.overview(initial, NOW)
    assert defense["current"] == 3 and defense["target"] == 10
    assert level["progressComplete"] and not level["ready"] and not claims(initial)
    assert level["characterQuest"]["title"] == "Beyond Virujansi"
    assert level["shardRequirements"][0]["missing"] == 65
    assert questera.plans(initial, {"serverTime": NOW}) == []
    assert not claims(state(129, {130: (26, 26, False)}))
    claim, = claims(state(130, {130: (26, 26, False)}))
    assert claim["method"] == "ClaimQuestsAndHeadlines" and claim["service"] == "SagaRpc"
    assert claim["payload"] == field(1, KEYS[130])
    assert not claims(state(130, {130: (26, 26, True)}))
    assert not claims(state(130, {130: (25, 26, False)}))


def test_all_four_chapters_and_ability_names_use_the_actual_counters():
    initial = state(65, {gate: (0, 5, False) for gate in KEYS})
    rows = objectives.overview(initial, NOW)
    assert len(rows) == 28
    assert {q["characterQuest"]["chapter"] for q in rows} == {1, 2, 3, 4}
    assert [q["characterQuest"]["position"] for q in rows[:7]] == list(range(1, 8))
    assert not any("[" in q["description"] for q in rows)
    data = {"serverTime": NOW, "roster": [{"definition": BASE}]}
    conditions = {r["id"]: r for r in questcombat.conditions(initial, data, observed={})}
    for gate in (75, 140):
        check = conditions[KEYS[gate]]
        assert check["kind"] == "ability-use" and check["base"] == BASE
        assert check["eligible"] and not check["available"]
    assert "Pao" in conditions[KEYS[100]]["combatReason"]
    assert "Biggs" in conditions[KEYS[160]]["combatReason"]
    assert not claims(initial)


def test_chapter_reward_requires_all_seven_verified_claims_and_is_not_reclaimed():
    block = cq.INDEX[KEYS[70]]["blockId"]
    counters = {gate: (1, 1, True) for gate in sorted(KEYS)[:7]}
    initial = state(130, counters)
    action, = claims(initial)
    assert action["key"] == "headline:" + block and action["payload"] == field(2, block)
    initial[83][0] += field(8, block)
    assert not claims(initial)
    del counters[130]
    assert not claims(state(130, counters))


def test_smart_rollup_only_after_reconciling_fresh_state():
    initial = state(65, {70: (1, 1, False), 75: (0, 5, False), 130: (26, 26, False)})
    local = SimpleNamespace(quest_completion_requested=True, valid=True, dirty=False,
                            daily_reset_reached=False, period_rollover=False)
    result = {}
    smart_snapshot.report_quests(SimpleNamespace(_initial=initial), local, {"serverTime": NOW}, result, True)
    row, = result["characterQuests"]
    assert (row["total"], row["progressComplete"], row["collected"], row["nextGate"]) == (3, 2, 65, 70)
    assert row["completedLocked"] == 2 and row["ready"] == 0
    result = {}
    smart_snapshot.report_quests(SimpleNamespace(_initial=initial), local, {"serverTime": NOW}, result, False)
    assert "characterQuests" not in result

def test_shard_gate_does_not_block_a_named_era_level_with_owned_inputs():
    initial = state(65, {325: (35, 36, False), 255: (35, 32, False)})
    initial[84] = [field(1, "ERA11_ROGUEONE") + field(3, field(1, BASE) + field(2, 35))]
    data = dict(serverTime=NOW, level=65, currencies=[dict(type=50, quantity=3400)])
    plan, = questera.plans(initial, data)
    assert (plan["base"], plan["current"], plan["level"]) == (BASE, 35, 36)
    assert not questera.quote(initial, data, plan)
    data["objectives"] = objectives.overview(initial, NOW)
    questera.attach_character_levels(initial, data)
    pending = data["objectives"][0]["eraUpgrade"]
    assert not pending["available"] and len(pending["shortfalls"]) == 2
    assert "eraUpgrade" not in data["objectives"][1]
    for key, amount in [("era_upgrade_basic_2", 50), ("era_upgrade_special_1", 10)]:
        initial[5][0] += field(5, field(1, key) + field(2, amount))
    option = questera.quote(initial, data, plan)
    assert option["costs"] == {50: 3400} and option["beforeLevel"] == 35
    assert not claims(initial)
    data["currencies"][0]["quantity"] -= 1
    assert not questera.quote(initial, data, plan)
    row = data["objectives"][0]
    assert not questera.character_level(dict(row, claimBlocked="Unexpected requirement"))
    assert not questera.character_level(dict(row, shardRequirements=[]))
