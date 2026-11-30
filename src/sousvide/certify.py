"""Issue a HACCP verdict only from evidence that verifies.

Fail closed: if the hash chain is broken, the logged timestamps run backwards, or a reading is not a
finite number, no verdict is computed at all. A PASS derived from tampered or reordered records is
worse than no record — it is a false proof that an inspector would trust.

What the chain cannot do alone: it is an unkeyed SHA-256 chain, so someone who edits readings can
re-run `log` and produce a fresh, internally valid chain — and cutting entries off the end leaves a
valid chain too. The defence is an anchor: record the head hash somewhere the ledger holder can't
rewrite, then pass it as `expect_head`. Without one, the verdict says it is unanchored.
"""
from .haccp import check_params, check_readings, cook_safety
from .ledger import verify_chain


def certify(chain, min_temp_c, hold_minutes, max_gap_minutes=None, expect_head=None):
    check_params(min_temp_c, hold_minutes, max_gap_minutes)  # bad parameters are a usage error
    if not isinstance(chain, list) or not chain:
        return {"verdict": "REFUSED", "reason": "ledger is empty or not a list of entries", "head": None}

    v = verify_chain(chain)
    if not v["ok"]:
        return {"verdict": "REFUSED", "head": None,
                "reason": f"ledger failed verification at entry {v['broken_at']}: {v['reason']}"}
    head = chain[-1]["hash"]

    if expect_head is not None and head != expect_head:
        return {"verdict": "REFUSED", "head": head,
                "reason": "head hash does not match the anchored value — entries were cut off, "
                          "added, or the whole chain was rebuilt"}

    readings = [e["reading"] for e in chain]
    try:
        check_readings(readings)
    except ValueError as e:
        return {"verdict": "REFUSED", "head": head, "reason": str(e)}
    for i in range(1, len(readings)):
        if readings[i]["t"] < readings[i - 1]["t"]:
            return {"verdict": "REFUSED", "head": head,
                    "reason": f"timestamps run backwards at entry {i} "
                              f"({readings[i - 1]['t']} -> {readings[i]['t']}) — records out of order"}

    if max_gap_minutes is None:
        # Without the logging interval nothing says the bath held between readings: three readings
        # 45 minutes apart would "pass". Unknown is not held — no PASS without the interval.
        return {"verdict": "UNPROVEN", "head": head, "anchored": expect_head is not None,
                "reason": "no logging interval (max gap) given — a hold across unlogged time "
                          "cannot be proven; pass --max-gap"}

    s = cook_safety(readings, min_temp_c, hold_minutes, max_gap_minutes)
    reason = f"held {s['held_minutes']:g}min (need {hold_minutes:g}min at >= {min_temp_c:g}C)"
    if s["evidence_gaps"]:
        reason += f"; {len(s['evidence_gaps'])} evidence gap(s) over {max_gap_minutes:g}min"
    return {"verdict": "PASS" if s["pass"] else "FAIL", "reason": reason, "safety": s,
            "head": head, "anchored": expect_head is not None}
