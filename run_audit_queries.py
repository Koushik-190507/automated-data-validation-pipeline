import os
import pandas as pd
import mysql.connector
from dotenv import load_dotenv

load_dotenv()

conn = mysql.connector.connect(
    host=os.getenv("DB_HOST"),
    port=int(os.getenv("DB_PORT")),
    user=os.getenv("DB_USER"),
    password=os.getenv("DB_PASSWORD"),
    database="labcorp_etl_db",
    ssl_disabled=False
)

with open("sql_audit_queries.sql", "r") as f:
    queries = [q.strip() for q in f.read().split(";") if q.strip()]

titles = [
    "1. QUARANTINE & RECONCILIATION AUDIT BREAKDOWN",
    "2. VENDOR FIRST-PASS ACCURACY SCORECARD",
    "3. VALIDATED CLINICAL ASSAY SUMMARY (51,550 RECORDS)"
]

for title, query in zip(titles, queries):
    print(f"\n=== {title} ===")
    df = pd.read_sql(query, conn)
    print(df.to_string(index=False))

conn.close()