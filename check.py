"""Compare exported room-reservation results. No system access or mutation."""
import argparse
import json
import sys
from pathlib import Path


class InvalidFixture(ValueError):
    pass


def unique_object(pairs):
    obj = {}
    for key, value in pairs:
        if key in obj:
            raise InvalidFixture(f"duplicate JSON key: {key!r}")
        obj[key] = value
    return obj


def reject_constant(token):
    raise InvalidFixture(f"non-JSON number: {token}")


def index(rows, side):
    if not isinstance(rows, list):
        raise InvalidFixture(f"{side} must be a list")
    result = {}
    for num, row in enumerate(rows, 1):
        if not isinstance(row, dict):
            raise InvalidFixture(f"{side} record {num} must be an object")
        rid = row.get("fixture_id")
        if not isinstance(rid, str) or not rid or rid.strip() != rid:
            raise InvalidFixture(f"{side} record {num} needs a nonblank, unpadded fixture_id")
        if rid in result:
            raise InvalidFixture(f"duplicate {side} fixture_id: {rid!r}")
        result[rid] = row
    return result


def normalize(row, side):
    field, factor = ("duration_minutes", 60) if side == "legacy" else ("duration_seconds", 1)
    duration = row.get(field)
    remind = row.get("send_reminder")
    # Python bool is a subclass of int; using an exact type check is deliberate.
    problems = []
    if type(duration) is not int or not (1 <= duration * factor <= 86400):
        problems.append(f"{field} must be an integer duration within one day")
    if type(remind) is not bool:
        problems.append("send_reminder must be an explicit boolean")
    if problems:
        return None, problems
    return {"duration_seconds": duration * factor, "send_reminder": remind}, []


def compare(fixture):
    if not isinstance(fixture, dict) or set(fixture) != {"legacy", "replacement"}:
        raise InvalidFixture("root must have exactly legacy and replacement lists")
    old = index(fixture["legacy"], "legacy")
    new = index(fixture["replacement"], "replacement")
    counts = dict(match=0, drift=0, review=0)
    rows = []
    for rid in sorted(old.keys() | new.keys()):
        row = {"fixture_id": rid}
        if rid not in old or rid not in new:
            row.update(status="review", reason="missing_legacy" if rid not in old else "missing_replacement")
        else:
            a, ap = normalize(old[rid], "legacy")
            b, bp = normalize(new[rid], "replacement")
            if ap or bp:
                row.update(status="review", reason="invalid_fields",
                           problems={"legacy": ap, "replacement": bp})
            else:
                differences = {
                    key: {"legacy": a[key], "replacement": b[key]}
                    for key in a if a[key] != b[key]
                }
                row.update(status="drift" if differences else "match", differences=differences)
        counts[row["status"]] += 1
        rows.append(row)
    release = "hold" if not rows or counts["drift"] or counts["review"] else "pass"
    return {"release": release, "counts": counts, "rows": rows,
            "note": "No fixtures supplied." if not rows else None}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("fixture", type=Path)
    args = parser.parse_args(argv)
    try:
        payload = json.loads(args.fixture.read_text(encoding="utf-8"),
                             object_pairs_hook=unique_object, parse_constant=reject_constant)
        report = compare(payload)
    except (OSError, ValueError, RecursionError) as exc:
        print(f"Unreadable fixture: {exc}", file=sys.stderr)
        return 2
    print(json.dumps(report, indent=2, sort_keys=True, ensure_ascii=True))
    return 0 if report["release"] == "pass" else 1


if __name__ == "__main__":
    sys.exit(main())
