"""Offline audit of retained Smart queue results and saved quest snapshots.

Only reads caller-supplied JSON files. No game imports, credentials, RPCs,
retries, or mutable account operations. A finished queue is not proof that
quests are complete; that claim requires a final saved snapshot per account.
"""
import argparse
import json
import re
from pathlib import Path


def _safe(value):
    value = str(value or "")
    value = re.sub(r"https?://\S+", "[endpoint]", value)
    value = re.sub(r"(?i)\b(token|authid|authorization|cookie|password|nonce)\s*[:=]\s*\S+", r"\1=[redacted]", value)
    return value[:500]


def _dict(value):
    return value if isinstance(value, dict) else {}


def _list(value):
    return value if isinstance(value, list) else []


def _code(value):
    return str(value or "").replace("-", "")


def _quest_rows(snapshot):
    rows = snapshot.get("objectives")
    if not isinstance(rows, list):
        return None
    out = []
    for row in rows:
        if not isinstance(row, dict) or not row.get("id") or type(row.get("claimed")) is not bool:
            return None
        if not row["claimed"]:
            out.append({key: row[key] for key in ("id", "description", "current", "target", "ready", "claimBlocked", "passGated") if key in row})
    return out


def _progress(before, after):
    prior = {q["id"]: q for q in _list(before.get("objectives")) if isinstance(q, dict) and q.get("id")}
    changed = []
    for row in _list(after.get("objectives")):
        if not isinstance(row, dict) or row.get("id") not in prior:
            continue
        old = prior[row["id"]]
        if type(old.get("current")) is int and type(row.get("current")) is int and row["current"] > old["current"]:
            changed.append(dict(questId=row["id"],before=old["current"],after=row["current"],kind="saved-counter"))
        if old.get("claimed") is False and row.get("claimed") is True:
            changed.append(dict(questId=row["id"],kind="saved-claim"))
    return changed


def audit(before, after, expected_accounts, submitted_at):
    """Audit a specific submitted run, preserving missing/failed evidence.

    Inputs contain the normal `/api/status` projection plus optional
    `questSnapshots[allyCode]` with `syncedAt`, `snapshotRevision`, and the
    native-derived `objectives`. The submission time binds final snapshots to
    this run; previous status cards cannot satisfy it.
    """
    expected = {_code(code) for code in expected_accounts}
    if not expected or any(not re.fullmatch(r"\d{9}", code) for code in expected):
        raise ValueError("Explicit expected saved account identities are required")
    if type(submitted_at) not in (int, float) or submitted_at <= 0:
        raise ValueError("The actual queue submission timestamp is required")
    run = _dict(after.get("multiRun"))
    operation = _dict(after.get("operationProgress"))
    previous_operation = _dict(before.get("operationProgress"))
    seen = {}
    duplicates = []
    for row in _list(run.get("accounts")):
        if not isinstance(row, dict):
            continue
        code = _code(row.get("allyCode"))
        if code in seen:
            duplicates.append(code)
        seen[code] = row
    missing = sorted(expected - set(seen))
    extra = sorted(set(seen) - expected)
    fresh_run = bool(operation.get("id") and operation.get("id") != previous_operation.get("id") and
                     type(operation.get("startedAt")) in (int, float) and operation["startedAt"] >= submitted_at)
    terminal = bool(run.get("path") == "/api/action/smart.run" and run.get("running") is False and
                    operation.get("running") is False and fresh_run and not missing and not extra and not duplicates)
    finished_at = (operation["startedAt"] + operation["elapsedSeconds"]
                   if fresh_run and type(operation.get("elapsedSeconds")) in (int, float) and operation["elapsedSeconds"] >= 0 else None)
    snapshots = _dict(after.get("questSnapshots"))
    prior_snapshots = _dict(before.get("questSnapshots"))
    rows = []
    for code in sorted(expected):
        account = _dict(seen.get(code))
        result = _dict(account.get("result"))
        failure_rows = _list(result.get("stageFailures"))
        snapshot = _dict(snapshots.get(code))
        final = bool(terminal and finished_at is not None and snapshot.get("snapshotRevision") and snapshot.get("allyCode") == code and
                     type(snapshot.get("syncedAt")) in (int, float) and
                     snapshot["syncedAt"] >= finished_at)
        remaining = _quest_rows(snapshot) if final else None
        within_budget = bool(type(account.get("crystalsSpent")) is int and type(account.get("crystalLimit")) is int and
                             0 <= account["crystalsSpent"] <= account["crystalLimit"])
        successful = bool(terminal and not run.get("error") and not run.get("completedWithErrors") and within_budget and account.get("ok") is True and not account.get("error") and
                          not account.get("completedWithErrors") and not result.get("error") and
                          not result.get("completedWithErrors") and not failure_rows and not result.get("warnings"))
        blockers = []
        for stage, detail in _dict(result.get("details")).items():
            for item in _list(_dict(detail).get("results")):
                if isinstance(item, dict) and item.get("status") in ("blocked", "waiting", "official battle required", "unverified", "no quest progress"):
                    blockers.append(dict(stage=_safe(stage),questId=item.get("questId"),status=item["status"],reason=_safe(item.get("reason"))))
        rows.append(dict(allyCode=code,name=_safe(account.get("name")),present=bool(account),
                         executionSucceeded=successful,error=_safe(account.get("error") or result.get("error")) or None,
                         stageFailures=[{k: _safe(row[k]) for k in ("activity", "reason", "request", "responseCode", "failurePolicy") if k in row} for row in failure_rows if isinstance(row, dict)],
                         crystalsSpent=account.get("crystalsSpent"),crystalLimit=account.get("crystalLimit"),
                         finalQuestStateVerified=remaining is not None,remainingQuests=remaining,
                         savedProgress=_progress(_dict(prior_snapshots.get(code)), snapshot) if remaining is not None else [],
                         blockers=blockers))
    return dict(schema=1,submittedAt=submitted_at,operationId=operation.get("id"),freshRun=fresh_run,finishedAt=finished_at,
                expectedAccounts=len(expected),missingAccounts=missing,unexpectedAccounts=extra,duplicateAccounts=duplicates,
                runFinished=terminal,executionSucceeded=terminal and all(row["executionSucceeded"] for row in rows),
                allQuestsVerifiedComplete=terminal and all(row["executionSucceeded"] and row["finalQuestStateVerified"] and row["remainingQuests"] == [] for row in rows),
                accounts=rows)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--before", type=Path, required=True)
    parser.add_argument("--after", type=Path, required=True)
    parser.add_argument("--account", action="append", required=True)
    parser.add_argument("--submitted-at", type=float, required=True)
    args = parser.parse_args()
    before = json.loads(args.before.read_text(encoding="utf-8-sig"))
    after = json.loads(args.after.read_text(encoding="utf-8-sig"))
    print(json.dumps(audit(before, after, args.account, args.submitted_at), indent=2))


if __name__ == "__main__":
    main()
