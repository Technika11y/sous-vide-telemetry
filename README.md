# Sous-Vide Precision Telemetry

> A **tamper-evident** (hash-chained) temperature ledger plus a **HACCP cook-safety** check —
> proof-of-compliance for sous-vide and other time-and-temperature cooking.
>
> Part of the **Technika11y** suite · *Root access for everyone.*

[![ci](https://github.com/technika11y/sous-vide-telemetry/actions/workflows/ci.yml/badge.svg)](https://github.com/technika11y/sous-vide-telemetry/actions/workflows/ci.yml)
![status](https://img.shields.io/badge/status-pre--alpha-orange)
![license](https://img.shields.io/badge/license-Apache--2.0-blue)
![python](https://img.shields.io/badge/python-3.10%2B-informational)

---

## Quick start

```bash
git clone https://github.com/technika11y/sous-vide-telemetry && cd sous-vide-telemetry
PYTHONPATH=src python3 -m sousvide.cli check examples/cook.json
```

## Status — read this first

**Pre-alpha (`v0.2.0a0`). Honest state of the code:**

| Capability | State |
|---|---|
| Hash-chained ledger (SHA-256) over temperature readings | ✅ works, tested |
| Verify detects alteration / insertion / removal / reorder | ✅ works, tested |
| HACCP check: temp held ≥ threshold for ≥ N contiguous minutes | ✅ works, tested |
| **Evidence gaps**: with `max_gap_minutes` (your logger interval), a gap longer than that resets the hold and is reported — no more assuming the bath held temperature between sparse readings | ✅ works, tested |
| `certify` a **stored** ledger: HACCP verdict only if the chain verifies, timestamps never run backwards and every value is a finite number (NaN is refused); otherwise `REFUSED`. No logging interval → `UNPROVEN`, never PASS | ✅ works, tested (1,100 seeded tamper trials — edit, delete, insert, reorder — all caught by `verify`; the 500 also run through `certify` are all refused) |
| Catch a ledger that was **edited and re-chained**, or had entries **cut off the end** | ✅ only with `--expect-head` (a head hash you recorded elsewhere) — without an anchor ❌ not possible; see [Limits](#limits) |
| A malformed cook file (bad JSON, NaN, wrong shape) or bad arguments exit 2 with a message; a malformed or empty ledger is `REFUSED` (exit 1) | ✅ works, tested |
| `log` / `verify` / `check` CLI, exit codes for CI | ✅ works |
| Live circulator integration, signed ledgers, multi-stage cook profiles | ⚠️ not built — [roadmap](#roadmap) |

**Scope of the guarantee:** the chain shows a stored log was **not altered in place** after the
fact. A ledger that was edited and re-chained, or cut short, is caught only against a head hash you
recorded elsewhere (`--expect-head`; see [Limits](#limits)). It does *not* prove the readings were
true when captured — trust the sensor, and sign the ledger if you need non-repudiation. See
[`SECURITY.md`](SECURITY.md).

## Why it exists

Health inspectors want evidence a cook hit its time-and-temperature target — and that the log
wasn't edited afterward. This produces both: a HACCP pass/fail from the readings, and a hash chain
where changing a past reading is detectable — fully so once the head hash is anchored.

## Usage

```bash
# produce a ledger you can persist
PYTHONPATH=src python -m sousvide.cli log examples/cook.json > ledger.json

# later, check the chain is internally consistent
PYTHONPATH=src python -m sousvide.cli verify ledger.json

# HACCP cook-safety + chain integrity in one shot
PYTHONPATH=src python -m sousvide.cli check examples/cook.json

# a HACCP verdict from the STORED ledger, checked against the head hash `log` printed
PYTHONPATH=src python -m sousvide.cli certify ledger.json --min-temp 54.4 --hold 90 --max-gap 10 \
  --expect-head <hash>
```

Alter any reading in `ledger.json` and `verify` reports exactly which entry broke the chain;
`certify` refuses to give a verdict at all:

```
certify: REFUSED — ledger failed verification at entry 3: hash mismatch (reading altered)
```

**Set `max_gap_minutes` to your logger's interval.** Three readings 45 minutes apart do not prove
the bath held temperature in between. With the interval set, a gap longer than it breaks the hold
and is reported (`examples/cook-sparse.json`):

```
haccp: FAIL — held 0min (need 90min at >= 54.4C)
  evidence gap: no readings from t=5 to t=50 (45min)
  evidence gap: no readings from t=50 to t=95 (45min)
```

Leave it out and there is no PASS: `check` and `certify` answer `UNPROVEN` (exit 1), because
nothing shows the bath held between readings.

## Limits

The chain is plain, unkeyed SHA-256. That makes it **tamper-evident only against someone who doesn't
re-run the tool.** It catches a reading changed, inserted, reordered or removed from the middle of a
stored ledger. It does not, on its own, catch:

- **a rebuilt chain** — edit the readings, run `log` again, and the new chain is internally valid;
- **a truncated chain** — cut entries off the end and what's left is still a valid chain.

Both are closed the same way: an **anchor**. `log` prints the head hash; record it somewhere the
person holding the ledger can't rewrite — the paper HACCP sheet, an email to the inspector, a
ticket — and certify with `--expect-head <hash>`. Without it, `certify` says the verdict is
unanchored. Signed ledgers (so the anchor is a signature, not a copied hash) are on the roadmap.

## Roadmap

- [ ] Adapters for common immersion circulators
- [ ] Cryptographic signing of the chain head (non-repudiation)
- [ ] Multi-stage cook profiles (sear → hold → chill)
- [ ] Pairs with the Inventory Traceability Ledger (OPS-03)
- [ ] SARIF output + the shared Technika11y CI gate
- [x] Anchored verification (`certify --expect-head`)

## License

[Apache-2.0](LICENSE). See [`SECURITY.md`](SECURITY.md).

---

**Part of the [Technika11y](https://github.com/technika11y) suite** · [technika11y.github.io](https://technika11y.github.io/) · security, compliance, and accessibility as one discipline.
