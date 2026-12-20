"""Local account checklist. Never read credentials or modify saved accounts."""
import json
import os
import re
import tempfile
import threading
from pathlib import Path

FORMAT = "swgoh-account-list-v1"
MAX_BYTES = 32768
_guard = threading.Lock()


def validate(value):
    if not isinstance(value, dict) or set(value) != {"format", "accounts"} or value["format"] != FORMAT:
        raise ValueError("Select a Companion account list.")
    rows = value["accounts"]
    if not isinstance(rows, list) or len(rows) > 100:
        raise ValueError("Invalid account count.")
    result = {}
    for row in rows:
        if not isinstance(row, dict) or set(row) != {"allyCode", "name"}:
            raise ValueError("Only names and ally codes are accepted.")
        code, name = row["allyCode"], row["name"]
        if not isinstance(code, str) or not re.fullmatch(r"[0-9]{9}", code):
            raise ValueError("Invalid ally code.")
        if not isinstance(name, str) or not 1 <= len(name.strip()) <= 96 or not name.isprintable():
            raise ValueError("Invalid account name.")
        result.setdefault(code, {"allyCode": code, "name": name.strip()})
    return result


def update(folder, action, incoming=None):
    path = Path(folder) / "account-list-v1.json"
    with _guard:
        if action == "clear":
            path.unlink(missing_ok=True)
            return {"format": FORMAT, "accounts": []}
        rows = validate(json.loads(path.read_text(encoding="utf-8"))) if path.exists() else {}
        if action == "merge":
            new = validate(incoming)
            if not new:
                raise ValueError("Empty list.")
            for code, row in new.items():
                rows.setdefault(code, row)
        elif action != "read":
            raise ValueError("Unknown action.")
        result = {"format": FORMAT, "accounts": list(rows.values())}
        if action == "merge":
            data = json.dumps(result, ensure_ascii=False).encode("utf-8")
            if len(data) > MAX_BYTES or len(rows) > 100:
                raise ValueError("The combined list is too large.")
            path.parent.mkdir(parents=True, exist_ok=True)
            with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as temp:
                try:
                    temp.write(data)
                    temp.close()
                    os.replace(temp.name, path)
                finally:
                    temp.close()
                    Path(temp.name).unlink(missing_ok=True)
        return result


def handle(handler):
    from runtime_config import data_directory
    try:
        size = int(handler.headers.get("Content-Length", "0"))
        if not 0 < size <= MAX_BYTES + 128:
            return handler.reply({"error": "Choose an account list under 32 KB."}, 413)
        request = json.loads(handler.rfile.read(size))
        if not isinstance(request, dict) or set(request) != ({"action","list"} if request.get("action") == "merge" else {"action"}):
            raise ValueError()
        result = update(data_directory(), request["action"], request.get("list"))
    except (ValueError, TypeError, RecursionError, OSError):
        return handler.reply({"error": "Cannot use this list. Check the file and local storage."}, 400)
    return handler.reply(result)
