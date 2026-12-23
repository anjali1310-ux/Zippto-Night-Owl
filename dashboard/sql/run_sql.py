import duckdb
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parents[2]
SQL_FILE = BASE_DIR / "dashboard" / "sql" / "business_analysis.sql"

con = duckdb.connect()

sql_code = SQL_FILE.read_text(encoding="utf-8")
queries = [q.strip() for q in sql_code.split(";") if q.strip()]

print("Total SQL statements:", len(queries))

for i, query in enumerate(queries, 1):
    result = con.execute(query)

    if result.description is not None:
        print(f"\n========== QUERY {i} ==========")
        print(result.fetchdf().to_string(index=False))

con.close()

print("\nSQL analysis completed!")
