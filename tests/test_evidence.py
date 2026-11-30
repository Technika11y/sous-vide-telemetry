import random
import unittest

from sousvide.certify import certify
from sousvide.haccp import cook_safety
from sousvide.ledger import build_chain, verify_chain


class EvidenceGapTests(unittest.TestCase):
    SPARSE = [{"t": 5, "temp_c": 55.1}, {"t": 50, "temp_c": 56.0}, {"t": 95, "temp_c": 55.0}]

    def test_legacy_behaviour_unchanged_without_max_gap(self):
        self.assertTrue(cook_safety(self.SPARSE, 54.4, 90)["pass"])

    def test_blind_spots_break_the_hold(self):
        s = cook_safety(self.SPARSE, 54.4, 90, max_gap_minutes=10)
        self.assertFalse(s["pass"], "three readings 45min apart are not proof of a 90min hold")
        self.assertEqual(len(s["evidence_gaps"]), 2)
        self.assertEqual(s["evidence_gaps"][0]["minutes"], 45)

    def test_dense_logging_still_passes(self):
        rs = [{"t": t, "temp_c": 55.5} for t in range(0, 100, 5)]
        self.assertTrue(cook_safety(rs, 54.4, 90, max_gap_minutes=10)["pass"])


class CertifyTests(unittest.TestCase):
    def dense(self):
        return [{"t": t, "temp_c": 55.5} for t in range(0, 100, 5)]

    def test_good_ledger_certifies(self):
        self.assertEqual(certify(build_chain(self.dense()), 54.4, 90, 10)["verdict"], "PASS")

    def test_tampered_ledger_is_refused_not_failed(self):
        chain = build_chain(self.dense())
        chain[3]["reading"]["temp_c"] = 99.0
        c = certify(chain, 54.4, 90, 10)
        self.assertEqual(c["verdict"], "REFUSED")
        self.assertIn("entry 3", c["reason"])

    def test_backwards_timestamps_are_refused(self):
        rs = self.dense()
        rs[4], rs[5] = rs[5], rs[4]  # logger wrote these out of order; chain is still valid
        c = certify(build_chain(rs), 54.4, 90, 10)
        self.assertEqual(c["verdict"], "REFUSED")
        self.assertIn("backwards", c["reason"])


class TamperPropertyTests(unittest.TestCase):
    """Randomized: ANY single alteration or deletion is caught at exactly that entry."""

    def _chain(self, rng):
        n = rng.randint(3, 40)
        return build_chain([{"t": i * 5, "temp_c": round(rng.uniform(50, 60), 1)} for i in range(n)])

    def test_any_altered_reading_is_detected_where_it_happened(self):
        rng = random.Random(4242)
        for _ in range(300):
            chain = self._chain(rng)
            i = rng.randrange(len(chain))
            chain[i]["reading"]["temp_c"] = round(chain[i]["reading"]["temp_c"] + rng.choice([-0.1, 0.1, 5]), 1)
            v = verify_chain(chain)
            self.assertFalse(v["ok"])
            self.assertEqual(v["broken_at"], i)

    def test_any_deleted_entry_is_detected_where_it_happened(self):
        rng = random.Random(4343)
        for _ in range(300):
            chain = self._chain(rng)
            i = rng.randrange(len(chain) - 1)  # deleting the last entry is undetectable without an anchor
            del chain[i]
            v = verify_chain(chain)
            self.assertFalse(v["ok"])
            self.assertEqual(v["broken_at"], i)

    def test_any_inserted_entry_is_detected(self):
        rng = random.Random(4444)
        for _ in range(200):
            chain = self._chain(rng)
            i = rng.randrange(1, len(chain))
            # a forged entry that is itself well-formed and correctly hashed against its own prev
            fake = build_chain([{"t": chain[i - 1]["reading"]["t"] + 1, "temp_c": 60.0}])[0]
            chain.insert(i, fake)
            v = verify_chain(chain)
            self.assertFalse(v["ok"])
            self.assertEqual(certify(chain, 54.4, 1, 10)["verdict"], "REFUSED")

    def test_any_reordering_is_detected(self):
        rng = random.Random(4545)
        for _ in range(200):
            chain = self._chain(rng)
            i = rng.randrange(len(chain) - 1)
            chain[i], chain[i + 1] = chain[i + 1], chain[i]
            v = verify_chain(chain)
            self.assertFalse(v["ok"])
            self.assertEqual(v["broken_at"], i)
            self.assertEqual(certify(chain, 54.4, 1, 10)["verdict"], "REFUSED")

    def test_altered_and_deleted_ledgers_are_refused_by_certify(self):
        rng = random.Random(4646)
        for _ in range(100):
            chain = self._chain(rng)
            i = rng.randrange(len(chain) - 1)
            if rng.random() < 0.5:
                chain[i]["reading"]["temp_c"] += 1
            else:
                del chain[i]
            self.assertEqual(certify(chain, 54.4, 1, 10)["verdict"], "REFUSED")


if __name__ == "__main__":
    unittest.main()
