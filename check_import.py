"""Member 2 / Getnet. Run python check_import.py from the project root."""
import unittest
import ingest


class ImportCheck(unittest.TestCase):
    def test_validation(self):
        sample = next(ingest.read("prices"))
        additions = [sample, dict(sample, price="-5"), dict(sample, market_id="-1")]
        markets, commodities, series, prices, rejected = ingest.prepare(additions)
        self.assertEqual(rejected, {"duplicate observation": 1, "invalid price": 1,
                                    "invalid date or reference": 1})
        self.assertEqual((len(markets),len(commodities),len(series),len(prices)),
                         (327,96,119,66125))
        missing = {k for k,v in markets.items() if v[2] is None}
        self.assertEqual(len(missing), 1)
        self.assertEqual(sum(key[1] in missing for key in prices), 5)
        self.assertTrue(all(v is None for v in markets[next(iter(missing))][2:]))
        # See verify_pg.py for the second import into an already populated database.


if __name__ == "__main__":
    unittest.main(verbosity=2)
