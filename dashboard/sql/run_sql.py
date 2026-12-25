import duckdb
from pathlib import Path
import re

BASE_DIR = Path(__file__).resolve().parents[2]

SQL_FILE = BASE_DIR / "dashboard" / "sql" / "business_analysis.sql"

con = duckdb.connect()

sql_code = SQL_FILE.read_text(encoding="utf-8")

# Remove full-line SQL comments
clean_sql = re.sub(
    r"(?m)^\s*--.*?$",
    "",
    sql_code
)

queries = [
    q.strip()
    for q in clean_sql.split(";")
    if q.strip()
]

print("Total SQL statements:", len(queries))

for i, query in enumerate(queries, 1):
    try:
        result = con.execute(query)

        if result.description is not None:
            print(f"\n========== QUERY {i} ==========")
            print(result.fetchdf().to_string(index=False))

    except Exception as e:
        print(f"\nERROR IN QUERY {i}:")
        print(e)
        break

con.close()

print("\nSQL analysis completed!")