"""One command: load CSVs -> run checks -> save query results -> Excel report -> Tableau extract.

    python src/run_all.py                          # use the CSVs in data/
    python src/run_all.py --regenerate             # rebuild the synthetic CSVs first
    python src/run_all.py --as-of "2026-10-31 23:59"
"""
import argparse
import subprocess
import sys
from pathlib import Path
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
import build_database, build_report, build_tableau   # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--regenerate", action="store_true")
    ap.add_argument("--as-of")
    a = ap.parse_args()
    if a.regenerate:
        subprocess.run([sys.executable, str(ROOT / "src/generate_data.py")], check=True)
    con = build_database.build(a.as_of)
    results = ROOT / "reports" / "query_results"
    results.mkdir(parents=True, exist_ok=True)
    for f in sorted((ROOT / "sql").glob("*.sql"))[2:]:
        df = pd.read_sql(f.read_text(), con)
        df.to_csv(results / f"{f.stem}.csv", index=False)
        print(f"{f.name:38s}{len(df):4d} rows")
    print("report :", build_report.build(con).relative_to(ROOT))
    print("tableau:", build_tableau.build(con).relative_to(ROOT))


if __name__ == "__main__":
    main()
