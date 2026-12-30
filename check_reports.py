"""Member 3 / Beamlak. Run python check_reports.py. All changes stay in memory."""
import contextlib
import io
import unittest
import app
import offline


class QuarterlyCheck(unittest.TestCase):
    def test_calendar(self):
        with contextlib.redirect_stdout(io.StringIO()):
            db = offline.Preview()
            self.addCleanup(db.db.close)
            def compare(*flags):
                return app.run(db,app.parse(["compare",*flags]))
            baseline = compare()
            self.assertEqual(baseline,compare("--first","3663","--second","492"))
            self.assertEqual(baseline["2025 Q3"],2676)
            self.assertEqual(compare("--start","2025-02","--end","2025-05"),{})
            db.db.execute("""DELETE FROM g7.prices WHERE market_id=3663 AND yr=2025
                AND mo=9 AND commodity_id=104 AND priceflag='actual'""")
            del baseline["2025 Q3"]
            self.assertEqual(compare(),baseline)


if __name__ == "__main__":
    unittest.main(verbosity=2)
