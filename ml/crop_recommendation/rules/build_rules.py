"""Build rules.json next to this script using the adjacent data directory."""
import csv
import json
from pathlib import Path
from tempfile import NamedTemporaryFile

BASE = Path(__file__).resolve().parent
DATA = BASE / "data"
OUTPUT = BASE / "rules.json"
RULES_VERSION = "2026.12.1"

# Defaults allow a build with just the two CSV files.
DEFAULT_RULES = {
    "season": {"type": "category", "correctable": False, "outsideTolerable": "exclude"},
    "soil_ph": {"type": "range", "unit": "pH", "correctable": False, "outsideTolerable": "exclude"},
    "temperature_c": {"type": "range", "unit": "°C", "correctable": False, "outsideTolerable": "exclude"},
    "water": {"type": "flag", "correctable": False, "outsideTolerable": "exclude"},
    "nitrogen": {"type": "range", "unit": "kg/ha", "correctable": True, "outsideTolerable": "warn"},
    "phosphorus": {"type": "range", "unit": "kg/ha", "correctable": True, "outsideTolerable": "warn"},
    "potassium": {"type": "range", "unit": "kg/ha", "correctable": True, "outsideTolerable": "warn"},
}


def rows(filename):
    with (DATA / filename).open(encoding="utf-8-sig", newline="") as file:
        for row in csv.DictReader(file):
            if None in row or None in row.values():
                raise ValueError(f"Malformed row in {filename}: {row}")
            if not any(value.strip() for value in row.values()):
                continue
            if not row["crop_id"].strip():
                raise ValueError(f"Missing crop_id in {filename}")
            yield {key: value.strip() for key, value in row.items()}


def build_rules():
    settings = DATA / "rule_definitions.json"
    rules = DEFAULT_RULES
    if settings.exists():
        rules = json.loads(settings.read_text(encoding="utf-8-sig"))["rules"]

    crops = {}
    for row in rows("ranges.csv"):
        name, rule = row["crop_id"], row["rule"]
        crop = crops.setdefault(name, {})
        if rule in crop or rule not in rules or rule == "season":
            raise ValueError(f"Invalid or duplicate rule for {name}: {rule}")

        if rule == "water":
            flag = row["irrigation_required"].lower()
            if flag not in ("true", "false"):
                raise ValueError(f"Invalid irrigation flag for {name}")
            crop[rule] = {"irrigation_required": flag == "true"}
            continue

        ideal = [float(row["ideal_min"]), float(row["ideal_max"])]
        tolerable = [float(row["tolerable_min"]), float(row["tolerable_max"])]
        if not tolerable[0] <= ideal[0] <= ideal[1] <= tolerable[1]:
            raise ValueError(f"Invalid bounds for {name}: {rule}")
        if row["unit"] != rules[rule]["unit"]:
            raise ValueError(f"Wrong unit for {name}: {rule}")
        crop[rule] = {"ideal": ideal, "tolerable": tolerable}

    if not crops:
        raise ValueError("No crop ranges found")

    for crop in crops.values():
        crop["season"] = {"seasons": None, "states": None}

    for row in rows("seasons.csv"):
        name, season = row["crop_id"], row["season"]
        crop = crops.setdefault(name, {})
        info = crop.setdefault("season", {"seasons": None, "states": None})
        if season not in ("Kharif", "Rabi", "Zaid"):
            raise ValueError(f"Invalid season for {name}: {season}")
        if info["seasons"] is None:
            info["seasons"] = []
        if season in info["seasons"]:
            raise ValueError(f"Duplicate season for {name}: {season}")
        info["seasons"].append(season)

        # Preserve each state's own seasons, even when multiple states overlap.
        if row["states"]:
            if info["states"] is None:
                info["states"] = {}
            for code in row["states"].split("|"):
                code = code.strip()
                if len(code) != 2 or not code.isalpha() or not code.isupper():
                    raise ValueError(f"Invalid state code for {name}: {code}")
                allowed = info["states"].setdefault(code, [])
                if season in allowed:
                    raise ValueError(f"Duplicate state for {name}: {code}")
                allowed.append(season)

    return {
        "schemaVersion": 1,
        "rulesVersion": RULES_VERSION,
        "rules": rules,
        "crops": dict(sorted(crops.items())),
    }


def main():
    document = build_rules()
    content = json.dumps(document, ensure_ascii=False, allow_nan=False, separators=(",", ":"))
    # Replace the old file only after the new document is fully written.
    with NamedTemporaryFile(dir=BASE, delete=False, encoding="utf-8", mode="w") as file:
        temporary = Path(file.name)
    try:
        temporary.write_text(content, encoding="utf-8")
        temporary.replace(OUTPUT)
    finally:
        temporary.unlink(missing_ok=True)
    print(f"Saved {len(document['crops'])} crops to {OUTPUT}")


if __name__ == "__main__":
    main()
