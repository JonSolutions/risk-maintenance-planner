#!/usr/bin/env python3
import json
import sys


def main() -> int:
    if len(sys.argv) != 3:
        print("usage: planner INPUT_JSON OUTPUT_JSON", file=sys.stderr)
        return 2
    with open(sys.argv[1], "r", encoding="utf-8") as f:
        data = json.load(f)
    # Legacy single-stage placeholder. The multistage endogenous-information
    # optimizer described in /app/MODEL.md is not implemented yet.
    out = {
        "format_version": 1,
        "instance_id": data.get("instance_id"),
        "error": "multistage planner not implemented",
    }
    with open(sys.argv[2], "w", encoding="utf-8") as f:
        json.dump(out, f, sort_keys=True, separators=(",", ":"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
