"""sous-vide-telemetry <log|verify|check|certify> <file.json>

  log     <cook.json>    -> print the hash-chained ledger (persist this)
  verify  <ledger.json>  -> verify a stored ledger; exit 1 if tampered
  check   <cook.json>    -> HACCP cook-safety + chain integrity; exit 1 if either fails
  certify <ledger.json>  -> HACCP verdict from a STORED ledger, refused if the ledger doesn't verify
                            (--expect-head <hash> also refuses a truncated or rebuilt ledger)

Exit codes: 0 pass, 1 fail/refused/tampered, 2 unreadable input or bad arguments.
"""
import argparse
import json
import sys

from .certify import certify
from .haccp import check_readings, cook_safety
from .ledger import build_chain, verify_chain


def _safety_line(s):
    line = (f"haccp: {'PASS' if s['pass'] else 'FAIL'} — held {s['held_minutes']:g}min "
            f"(need {s['required_minutes']:g}min at >= {s['min_temp_c']:g}C)")
    for g in s["evidence_gaps"]:
        line += f"\n  evidence gap: no readings from t={g['from']:g} to t={g['to']:g} ({g['minutes']:g}min)"
    return line


def main(argv=None):
    argv = argv if argv is not None else sys.argv[1:]
    parser = argparse.ArgumentParser(prog="sous-vide-telemetry")
    parser.add_argument("command", choices=["log", "verify", "check", "certify"])
    parser.add_argument("file", help="cook JSON (log/check) or ledger JSON (verify/certify)")
    parser.add_argument("--min-temp", type=float, default=54.4, help="certify: min temp C")
    parser.add_argument("--hold", type=float, default=90, help="certify: required hold, minutes")
    parser.add_argument("--max-gap", type=float, default=None, help="certify: logging interval, minutes")
    parser.add_argument("--expect-head", default=None,
                        help="certify: the head hash you recorded when the cook was logged")
    args = parser.parse_args(argv)

    try:
        with open(args.file) as fh:
            data = json.load(fh, parse_constant=_reject_constant)
    except (OSError, ValueError) as e:  # JSONDecodeError is a ValueError
        print(f"sous-vide-telemetry: cannot read {args.file}: {e}", file=sys.stderr)
        return 2
    try:
        return _run(args, data)
    except ValueError as e:
        print(f"sous-vide-telemetry: {e}", file=sys.stderr)
        return 2


def _reject_constant(name):
    raise ValueError(f"{name} is not a valid number in a temperature log")


def _run(args, data):

    if args.command == "verify":
        v = verify_chain(data)  # data is the stored ledger (list of entries)
        print(f"chain: {v['reason']}", file=sys.stderr)
        return 0 if v["ok"] else 1

    if args.command == "certify":
        c = certify(data, args.min_temp, args.hold, args.max_gap, args.expect_head)
        print(f"certify: {c['verdict']} — {c['reason']}", file=sys.stderr)
        if c["verdict"] in ("PASS", "FAIL", "UNPROVEN"):
            if args.expect_head is None:
                print(f"  note: unanchored — head {c['head']}; without --expect-head a rebuilt or "
                      f"truncated ledger would also verify", file=sys.stderr)
        return 0 if c["verdict"] == "PASS" else 1

    if not isinstance(data, dict):
        raise ValueError("cook file must be a JSON object with a readings list")
    readings = data.get("readings", [])
    if args.command == "log":
        check_readings(readings)
        chain = build_chain(readings)
        print(json.dumps(chain, indent=2))
        if chain:
            print(f"head: {chain[-1]['hash']}\n  record this where the ledger holder can't rewrite it "
                  f"(e.g. the HACCP sheet), then certify with --expect-head", file=sys.stderr)
        return 0

    # check
    max_gap = data.get("max_gap_minutes")
    chain_v = verify_chain(build_chain(readings))
    safety = cook_safety(readings, data.get("min_temp_c", 54.4), data.get("hold_minutes", 90), max_gap)
    print(f"chain: {chain_v['reason']}", file=sys.stderr)
    if max_gap is None:
        print("haccp: UNPROVEN — no max_gap_minutes in the cook file, so nothing shows the bath held "
              "between readings; set it to your logger's interval", file=sys.stderr)
        return 1
    print(_safety_line(safety), file=sys.stderr)
    return 0 if (chain_v["ok"] and safety["pass"]) else 1


if __name__ == "__main__":
    raise SystemExit(main())
