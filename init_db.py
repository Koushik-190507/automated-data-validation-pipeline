import os
import mysql.connector
from dotenv import load_dotenv

load_dotenv()

conn = mysql.connector.connect(
    host=os.getenv("DB_HOST"),
    port=int(os.getenv("DB_PORT")),
    user=os.getenv("DB_USER"),
    password=os.getenv("DB_PASSWORD"),
    ssl_disabled=False
)

cursor = conn.cursor()

with open("schema.sql", "r") as f:
    sql_commands = f.read().split(";")

for command in sql_commands:
    stmt = command.strip()
    if stmt:
        cursor.execute(stmt)

conn.commit()

cursor.execute("USE labcorp_etl_db;")
cursor.execute("SHOW TABLES;")
tables = [row[0] for row in cursor.fetchall()]
print("Connected successfully! Tables created in labcorp_etl_db:", tables)

cursor.close()
conn.close()