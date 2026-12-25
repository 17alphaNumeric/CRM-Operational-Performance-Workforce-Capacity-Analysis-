"""Load the four CSVs into SQLite with keys and checks enforced, then create the view."""
from pathlib import Path
import sqlite3
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
DB = ROOT / "data" / "crm.sqlite"


def build(as_of=None):
    DB.unlink(missing_ok=True)
    con = sqlite3.connect(DB)
    con.executescript((ROOT / "sql/00_schema.sql").read_text())
    for table in ["sla_targets", "customers", "employees", "support_tickets"]:   # parents first
        pd.read_csv(ROOT / "data" / f"{table}.csv").to_sql(table, con, if_exists="append", index=False)
    if as_of is None:   # default: end of the month of the newest ticket
        newest = con.execute("SELECT MAX(created_at) FROM support_tickets").fetchone()[0]
        as_of = (pd.Timestamp(newest) + pd.offsets.MonthEnd(0)).strftime("%Y-%m-%d 23:59")
    con.execute("INSERT INTO snapshot VALUES (?)", (as_of,))
    con.executescript((ROOT / "sql/01_ticket_facts_view.sql").read_text())
    con.commit()
    assert not con.execute("PRAGMA foreign_key_check").fetchall(), "orphaned keys"
    n, v = (con.execute(f"SELECT COUNT(*) FROM {x}").fetchone()[0] for x in ("support_tickets", "v_ticket_facts"))
    assert n == v, "the joins dropped or duplicated tickets"
    return con


if __name__ == "__main__":
    print(f"{DB.name}: {build().execute('SELECT COUNT(*) FROM v_ticket_facts').fetchone()[0]} tickets")
