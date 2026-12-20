"""Export the two native character attack clips used by the Cantina catalogue.

This is an offline extraction step.  It reads each character's native Unity
Animator/controller from the local SWGoH cache, converts the selected clips to
the same compact Three.js track format as the existing idle exports, and
writes content-addressed files under ``character-models/attacks``.

The exporter intentionally does not substitute another character's motion.
If a native controller exposes fewer than two attack-like clips, the catalogue
records the missing role instead of inventing a generic animation.
"""

from __future__ import annotations

import argparse
import gc
import hashlib
import json
import os
import re
import subprocess
import time
from pathlib import Path

os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
os.environ.setdefault("OMP_NUM_THREADS", "1")

from extract_cantina_assets import DEFAULT_CACHE, load_bundle


ROLES = ("basic", "special")
EXCLUDED_WORDS = (
    "idle", "home", "homescrn", "homescreen", "detailscreen", "detail_idle", "fidget", "hurt", "hitreact", "hit_react", "hitreaction", "death", "die", "flex",
    "injured", "run", "walk", "sprint", "victory", "defeat", "taunt",
    "block", "dodge", "evade", "buff", "debuff", "heal", "revive",
    "stun", "turn", "spawn", "despawn", "summon", "intro", "outro",
)
SPECIAL_WORDS = ("special", "spcl", "ability", "ultimate", "limitbreak", "aoe")
SPECIAL_ACTION_WORDS = ("storm",)
SECONDARY_ACTION_WORDS = (
    "kiss", "cast", "spell", "swipe", "aoe", "logsmack", "grab", "rollinglogs",
    "trick", "cards", "usecontroller", "usetech", "shield", "anvil", "theway",
    "torture", "darktransfer", "advocate", "restore", "promotion", "sling", "forestambush",
    "push", "stem", "crack", "spine", "thrash", "roar", "callallies", "riseup", "smackdown",
    "chargegesture", "distraction", "erratic", "bash", "sunder", "storm", "insanity", "selfdestruct",
    "getthem", "quickdraw", "hologram", "destroyer", "explode", "rally", "bunkerdown", "binoculars",
    "backhand", "poppop", "bulletspray", "assist", "tranquilizer", "headweapon", "pistolshot", "tantrum", "flourish",
    "salute", "command", "vanish", "spying", "sawblade", "helicopter", "boom", "snipe",
    "goodness", "bafflingtrick", "action",
)
ATTACK_WORDS = (
    "attack", "atk", "basic", "strike", "shoot", "shot", "shots", "slash", "slic", "smash", "rend", "sunder",
    "punch", "melee", "fire", "blast", "slam", "stab", "swing", "throw", "chop", "cut",
    "carve", "crush", "bomb", "grenade", "missile", "missles", "rocket", "burst", "sweep",
    "stomp", "kick", "bite", "shock", "projection", "taser", "taze", "rapid", "sniper", "gun",
    "lightning", "force", "saber", "sword", "bow", "crossbow", "headweapon", "remote", "fingergun",
    "turret", "barrage", "toss", "tackle", "puck", "impale", "drain", "possess",
)


def compact_bytes(value: object) -> bytes:
    return json.dumps(value, ensure_ascii=False, separators=(",", ":")).encode("utf-8")


def atomic_bytes(path: Path, payload: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    pending = path.with_name(path.name + ".pending")
    pending.write_bytes(payload)
    pending.replace(path)


def atomic_json(path: Path, value: object) -> None:
    atomic_bytes(path, compact_bytes(value))


def pointer_id(pointer: object) -> int:
    return int(getattr(pointer, "m_PathID", 0) or 0)


def controller_clips(animator: object) -> list[tuple[object, object]]:
    controller = animator.m_Controller.read()
    overrides: dict[int, object] = {}
    if type(controller).__name__ == "AnimatorOverrideController":
        for pair in getattr(controller, "m_Clips", ()):
            original = pair.first if hasattr(pair, "first") else pair[0]
            replacement = pair.second if hasattr(pair, "second") else pair[1]
            if pointer_id(replacement):
                overrides[pointer_id(original)] = replacement
        controller = controller.m_Controller.read()

    result: list[tuple[object, object]] = []
    seen: set[tuple[int, str]] = set()
    for pointer in getattr(controller, "m_AnimationClips", ()):
        pointer = overrides.get(pointer_id(pointer), pointer)
        if not pointer_id(pointer):
            continue
        clip = pointer.read()
        name = str(getattr(clip, "m_Name", ""))
        key = (pointer_id(pointer), name)
        if key not in seen:
            result.append((pointer, clip))
            seen.add(key)
    return result


def classify_clip(name: str) -> str | None:
    lowered = name.lower()
    if "home" in lowered:
        return None
    if any(re.search(rf"(?<![a-z]){re.escape(word)}(?![a-z])", lowered) for word in EXCLUDED_WORDS):
        return None
    if any(word in lowered for word in SPECIAL_WORDS) or any(re.search(rf"(?<![a-z]){re.escape(word)}(?![a-z])", lowered) for word in SPECIAL_ACTION_WORDS):
        return "special"
    if any((re.search(rf"(?<![a-z]){re.escape(word)}(?![a-z])", lowered) if word == "chop" else word in lowered) for word in ATTACK_WORDS):
        return "basic"
    if any((re.search(rf"(?<![a-z]){re.escape(word)}(?![a-z])", lowered) if word == "chop" else word in lowered) for word in SECONDARY_ACTION_WORDS):
        return "action"
    return None


def clip_score(name: str, role: str) -> tuple[int, str]:
    lowered = name.lower()
    if role == "basic":
        preferred = ("basic", "atk", "attack", "strike", "shoot", "shot", "slash")
    else:
        preferred = ("special", "spcl", "ability", "ultimate", "limitbreak")
    for index, word in enumerate(preferred):
        if word in lowered:
            return (index, lowered)
    return (len(preferred), lowered)


def attack_candidates(animator: object) -> list[dict[str, object]]:
    candidates: list[dict[str, object]] = []
    for pointer, clip in controller_clips(animator):
        name = str(getattr(clip, "m_Name", ""))
        kind = classify_clip(name)
        if kind is None:
            continue
        duration = None
        muscle = getattr(clip, "m_MuscleClip", None)
        if muscle is not None:
            start = float(getattr(muscle, "m_StartTime", 0.0) or 0.0)
            stop = float(getattr(muscle, "m_StopTime", 0.0) or 0.0)
            if stop > start:
                duration = round(stop - start, 6)
        candidates.append({
            "name": name,
            "pathId": str(pointer_id(pointer)),
            "kind": kind,
            **({"duration": duration} if duration is not None else {}),
            "pointer": pointer,
            "clip": clip,
        })
    candidates.sort(key=lambda row: (str(row["name"]).lower(), str(row["pathId"])))
    return candidates


def choose_attacks(candidates: list[dict[str, object]]) -> dict[str, dict[str, object] | None]:
    chosen: dict[str, dict[str, object] | None] = {"basic": None, "special": None}
    remaining = list(candidates)

    basic = sorted(
        (row for row in remaining if row["kind"] in ("basic", "action")),
        key=lambda row: (0 if row["kind"] == "basic" else 1, clip_score(str(row["name"]), "basic")),
    )
    if basic:
        chosen["basic"] = {**basic[0], "selectionReason": "native-basic-name"}
        remaining.remove(basic[0])
    elif remaining:
        # Some controllers name both playable attacks as special variants.
        # Preserve a real native clip rather than falling back to another unit.
        fallback = sorted(remaining, key=lambda row: (str(row["name"]).lower(), str(row["pathId"])))[0]
        chosen["basic"] = {**fallback, "selectionReason": "first-native-attack"}
        remaining.remove(fallback)

    special = sorted((row for row in remaining if row["kind"] == "special"), key=lambda row: clip_score(str(row["name"]), "special"))
    if special:
        chosen["special"] = {**special[0], "selectionReason": "native-special-name"}
    elif remaining:
        fallback = sorted(remaining, key=lambda row: (str(row["name"]).lower(), str(row["pathId"])))[0]
        chosen["special"] = {**fallback, "selectionReason": "second-native-attack"}
    return chosen


def find_root_animator(env: object, main_file: str, slug: str) -> tuple[object, str]:
    exact_name = f"unit.char_{slug}_pre".lower()
    choices: list[tuple[bool, object, str]] = []
    for obj in env.objects:
        if getattr(obj.assets_file, "name", None) != main_file or obj.type.name != "Animator":
            continue
        animator = obj.read()
        if not getattr(animator.m_Controller, "m_PathID", 0) or not getattr(animator.m_Avatar, "m_PathID", 0):
            continue
        game_object = animator.m_GameObject.read()
        name = str(getattr(game_object, "m_Name", ""))
        choices.append((name.lower() == exact_name, animator, name))
    if not choices:
        raise ValueError("No native Animator with controller and Avatar")
    choices.sort(key=lambda row: (not row[0], row[2].lower()))
    _, animator, root_name = choices[0]
    return animator, root_name


def public_candidate(row: dict[str, object]) -> dict[str, object]:
    return {key: row[key] for key in ("name", "pathId", "kind", "duration") if key in row}


def run_converter(root: Path, model: Path, animator: object, selected: dict[str, object], role: str, work_dir: Path) -> tuple[dict[str, object], bytes]:
    clip = selected["clip"]
    payload = {
        "clip": selected["pointer"].read_typetree(),
        "avatar": animator.m_Avatar.read().object_reader.read_typetree(),
        "animatorRoot": str(selected.get("animatorRoot", "")),
        "model": str(model),
    }
    input_path = work_dir / f"native-attack-input-{role}.json"
    output_path = work_dir / f"native-attack-output-{role}.json"
    input_path.write_bytes(compact_bytes(payload))
    if output_path.exists():
        output_path.unlink()
    result = subprocess.run(
        ["node", "tools/convert_native_animation.mjs", str(input_path), str(output_path)],
        cwd=root,
        capture_output=True,
        text=True,
        timeout=90,
    )
    if result.returncode:
        raise ValueError(result.stderr.strip()[-700:] or result.stdout.strip()[-700:] or "native converter failed")
    data = json.loads(output_path.read_text(encoding="utf-8"))
    return data, compact_bytes(data)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--limit", type=int, default=0, help="stop after this many characters")
    parser.add_argument("--only", help="export one character key")
    parser.add_argument("--resume", action="store_true", help="skip characters already present in the catalogue")
    parser.add_argument("--probe", action="store_true", help="list native selections without converting or writing assets")
    args = parser.parse_args()

    root = Path(__file__).resolve().parents[1]
    os.chdir(root)
    model_manifest_path = root / "character-models" / "manifest.json"
    model_manifest = json.loads(model_manifest_path.read_text(encoding="utf-8"))
    models = model_manifest["models"]
    wanted = [slug.strip() for slug in args.only.split(",") if slug.strip()] if args.only else list(models)
    unknown = [slug for slug in wanted if slug not in models]
    if unknown:
        raise SystemExit(f"Unknown character key(s): {', '.join(unknown)}")

    output_dir = root / "character-models" / "attacks"
    catalogue_path = root / "character-models" / "attack-manifest.json"
    if catalogue_path.exists():
        catalogue = json.loads(catalogue_path.read_text(encoding="utf-8"))
    else:
        catalogue = {
            "version": 1,
            "kind": "native-character-attack-clips",
            "roles": list(ROLES),
            "format": "Three.js-compatible native animation tracks",
            "source": {
                "controller": "Unity character Animator/RuntimeAnimatorController",
                "converter": "tools/convert_native_animation.mjs",
                "modelManifest": "character-models/manifest.json",
            },
            "models": {},
            "errors": {},
        }

    report_path = root / "work" / "native-attack-extraction.json"
    report = {"running": True, "requested": len(wanted), "completed": 0, "withTwo": 0, "partial": 0, "failures": {}}
    processed = 0
    for slug in wanted:
        if args.resume and slug in catalogue["models"]:
            continue
        try:
            env, _, main_file = load_bundle(DEFAULT_CACHE, "char_" + slug + "_pre")
            animator, root_name = find_root_animator(env, main_file, slug)
            candidates = attack_candidates(animator)
            chosen = choose_attacks(candidates)
            if args.probe:
                names = ", ".join(f"{role}={chosen[role]['name'] if chosen[role] else '-'}" for role in ROLES)
                print(f"{slug}: {names} · candidates={len(candidates)}", flush=True)
                processed += 1
                if args.limit and processed >= args.limit:
                    break
                continue

            entry: dict[str, object] = {
                "modelFile": models[slug]["file"],
                "modelSha256": models[slug]["sha256"],
                "bundle": "char_" + slug + "_pre",
                "animatorRoot": root_name,
                "nativeCandidates": [public_candidate(row) for row in candidates],
            }
            for role in ROLES:
                selected = chosen[role]
                if selected is None:
                    entry[role] = None
                    continue
                selected["animatorRoot"] = root_name
                data, payload = run_converter(root, root / "character-models" / models[slug]["file"], animator, selected, role, root / "work")
                digest = hashlib.sha256(payload).hexdigest()
                filename = f"{slug}-{role}-{digest[:16]}.json"
                atomic_bytes(output_dir / filename, payload)
                entry[role] = {
                    "file": f"attacks/{filename}",
                    "sha256": digest,
                    "clip": data["name"],
                    "duration": data["duration"],
                    "tracks": len(data["tracks"]),
                    "humanoid": bool(data["humanoid"]),
                    "sourcePathId": selected["pathId"],
                    "selectionReason": selected["selectionReason"],
                }
            entry["missingRoles"] = [role for role in ROLES if entry[role] is None]
            catalogue["models"][slug] = entry
            catalogue["errors"].pop(slug, None)
            atomic_json(catalogue_path, catalogue)
            processed += 1
            if not entry["missingRoles"]:
                report["withTwo"] += 1
            else:
                report["partial"] += 1
            print(f"Native attacks {processed}/{len(wanted)}: {slug} · {entry['basic']['clip'] if entry['basic'] else '-'} · {entry['special']['clip'] if entry['special'] else '-'}", flush=True)
        except Exception as exc:  # keep the complete run going and record gaps
            catalogue["errors"][slug] = str(exc)
            atomic_json(catalogue_path, catalogue)
            report["failures"][slug] = str(exc)
            processed += 1
            print(f"No native attacks {slug}: {exc}", flush=True)
        report["completed"] = processed
        atomic_json(report_path, report)
        gc.collect()
        time.sleep(0.05)
        if args.limit and processed >= args.limit:
            break
    report["running"] = False
    report["catalogue"] = str(catalogue_path.relative_to(root))
    atomic_json(report_path, report)
    if args.probe:
        return
    print(f"Finished: {len(catalogue['models'])} characters, {report['withTwo']} with two clips, {len(report['failures'])} failures", flush=True)


if __name__ == "__main__":
    main()
