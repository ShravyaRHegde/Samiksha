"""Run: python -m tests.heldout.evaluate  (reporting only; do not tune the verifier against these)."""
import json
from pathlib import Path

from tests.test_trust import verdicts

rows = [json.loads(x) for x in (Path(__file__).parent / "claims.jsonl").read_text(encoding="utf-8").splitlines()]
false_supported, true_supported, true_contradicted = [], [], []
for row in rows:
    got = verdicts(row["claim"])
    ok = bool(got) and all(v == "supported" for v in got)
    if row["truth"] and ok:
        true_supported.append(row["id"])
    if row["truth"] and "contradicted" in got:
        true_contradicted.append(row["id"])
    if not row["truth"] and "supported" in got:
        false_supported.append(row["id"])
    print(row["id"], "true " if row["truth"] else "false", row["lang"], got)
true_total = sum(r["truth"] for r in rows)
print(f"true supported: {len(true_supported)}/{true_total}; true contradicted: {true_contradicted}")
print(f"false marked supported: {len(false_supported)}/{len(rows) - true_total} {false_supported}")
