"""HACCP cook-safety check: was the temperature held at or above a threshold for long enough?

Pure function over readings (`t` in minutes, `temp_c`). Measures the longest CONTIGUOUS stretch at
or above `min_temp_c`; any dip below resets the clock.

Evidence gaps: two readings 45 minutes apart say nothing about the temperature in between. With
`max_gap_minutes` set, any gap longer than the logging interval is a blind spot — the hold cannot be
proven across it, so the clock resets there too, and the gap is reported. Unknown is not "held".

Readings must be finite numbers. JSON parsers happily accept NaN, and every comparison with NaN is
false — so a NaN timestamp would silently skip both the ordering and the gap checks. Refuse it.
"""
import math


def _finite(x):
    if isinstance(x, bool) or not isinstance(x, (int, float)):
        return False
    try:
        return math.isfinite(x)
    except OverflowError:   # an int too large for a float (e.g. 1 followed by 400 zeros)
        return False


def check_readings(readings):
    """Raise ValueError unless every reading is {t, temp_c} with finite numeric values."""
    if not isinstance(readings, list):
        raise ValueError("readings must be a list")
    for i, r in enumerate(readings):
        if not isinstance(r, dict) or not _finite(r.get("t")) or not _finite(r.get("temp_c")):
            raise ValueError(f"reading {i} must have finite numeric t and temp_c, got {r!r}")


def check_params(min_temp_c, hold_minutes, max_gap_minutes):
    if not _finite(min_temp_c):
        raise ValueError("min temp must be a finite number")
    if not _finite(hold_minutes) or hold_minutes <= 0:
        raise ValueError("hold must be a finite number of minutes greater than 0")
    if max_gap_minutes is not None and (not _finite(max_gap_minutes) or max_gap_minutes <= 0):
        raise ValueError("max gap must be a finite number of minutes greater than 0")


def cook_safety(readings, min_temp_c, hold_minutes, max_gap_minutes=None):
    check_readings(readings)
    check_params(min_temp_c, hold_minutes, max_gap_minutes)
    ordered = sorted(readings, key=lambda r: r["t"])
    longest = 0.0
    run_start = None
    prev_t = None
    gaps = []
    for r in ordered:
        if max_gap_minutes is not None and prev_t is not None and r["t"] - prev_t > max_gap_minutes:
            gaps.append({"from": prev_t, "to": r["t"], "minutes": r["t"] - prev_t})
            run_start = None  # blind spot — no evidence the temperature held across it
        if r["temp_c"] >= min_temp_c:
            if run_start is None:
                run_start = r["t"]
            longest = max(longest, r["t"] - run_start)
        else:
            run_start = None
        prev_t = r["t"]
    return {
        "pass": longest >= hold_minutes,
        "held_minutes": longest,
        "required_minutes": hold_minutes,
        "min_temp_c": min_temp_c,
        "max_gap_minutes": max_gap_minutes,
        "evidence_gaps": gaps,
    }
