"""Member 5 / Nati / Python application and access control.
Run with python check_access.py using PGHOST, PGDATABASE and admin credentials.
"""
import contextlib
import io
import unittest
import psycopg
import app


class AccessTests(unittest.TestCase):
    def test_permissions_and_parameters(self):
        with psycopg.connect(user="postgres") as db:
            for login in ("g7_reader", "g7_checker", "g7_loader"):
                flags = db.execute("""
                    SELECT has_table_privilege(%s,'g7.report_prices','SELECT'),
                           has_table_privilege(%s,'g7.queue','SELECT'),
                           has_table_privilege(%s,'g7.observation','INSERT'),
                           has_function_privilege(%s,'g7.file_case(bigint,text,text)','EXECUTE'),
                           has_function_privilege(%s,'g7.resolve_case(bigint,text,text)','EXECUTE'),
                           has_any_column_privilege(%s,'g7.audit','UPDATE'),
                           has_any_column_privilege(%s,'g7.observation','UPDATE')
                """, (login,) * 7).fetchone()
                reviewer = login == "g7_checker"
                self.assertEqual(flags, (login != "g7_loader", reviewer, login == "g7_loader",
                                         reviewer, reviewer, False, False), login)
            db.execute("SET LOCAL ROLE g7_reader")
            with contextlib.redirect_stdout(io.StringIO()):
                valid = app.run(db, app.parse(["compare"]))
                invalid = app.run(db, app.parse(["compare", "--unit", "100 KG' OR 1=1 --"]))
            self.assertEqual(len(valid), 4)
            self.assertEqual(invalid, {})


if __name__ == "__main__":
    unittest.main(verbosity=2)
