"""Prefer checked character dialogue over stock synthetic trials, by exact speaker and text."""
def is_trial(row):
    return (row.get("kind") == "original-generated-dialogue"
            and row.get("engine") == "Kokoro v1.0"
            and not row.get("reference"))

def can_admit(entries, candidate):
    """Run after signal, identity and transcript checks. Never replace an original."""
    key = candidate["speaker"], candidate["text"]
    existing = [r for r in entries if r.get("status") == "ready"
                and (r["speaker"], r["text"]) == key]
    if not existing:
        return True
    if not all(is_trial(r) for r in existing):
        return False
    ref = candidate.get("reference") or {}
    identity = candidate.get("identity") or {}
    return bool(ref.get("sourceSha256") and ref.get("referenceSha256")
                and ref.get("definition") == candidate["speaker"]
                and ref["referenceSha256"] == identity.get("referenceSha256"))
