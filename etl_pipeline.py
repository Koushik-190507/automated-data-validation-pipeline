import os
import time
import pandas as pd
import numpy as np
import mysql.connector
from dotenv import load_dotenv

load_dotenv()

def get_db_connection():
    return mysql.connector.connect(
        host=os.getenv("DB_HOST"),
        port=int(os.getenv("DB_PORT")),
        user=os.getenv("DB_USER"),
        password=os.getenv("DB_PASSWORD"),
        database="labcorp_etl_db",
        ssl_disabled=False
    )

def batch_insert(cursor, conn, query, data, batch_size=5000):
    for i in range(0, len(data), batch_size):
        chunk = data[i:i + batch_size]
        cursor.executemany(query, chunk)
        conn.commit()

def run_pipeline():
    start_time = time.time()
    print("--- Starting Automated Clinical Data Validation & Reconciliation Pipeline ---")

    # 1. EXTRACT
    patients_df = pd.read_csv("data/master_patients.csv")
    internal_df = pd.read_csv("data/internal_reference_feed.csv")
    vendor_df = pd.read_csv("data/vendor_lab_feed_raw.csv")
    raw_count = len(vendor_df)
    print(f"[1/4] Extracted {raw_count:,} raw vendor records and {len(internal_df):,} internal reference records.")

    audit_records = []

    # 2. VALIDATE & QUARANTINE ANOMALIES
    # Rule A: Detect and remove duplicate result_ids
    dup_mask = vendor_df.duplicated(subset=["result_id"], keep="first")
    for _, row in vendor_df[dup_mask].iterrows():
        audit_records.append((
            row["result_id"], "DUPLICATE_RECORD", "result_id",
            str(row["result_id"]), "QUARANTINED_DUPLICATE"
        ))
    vendor_df = vendor_df[~dup_mask].copy()

    # Rule B: Detect and quarantine missing/null test values
    null_mask = vendor_df["test_value"].isna()
    for _, row in vendor_df[null_mask].iterrows():
        audit_records.append((
            row["result_id"], "MISSING_VALUE", "test_value",
            "NULL", "QUARANTINED_MISSING_VALUE"
        ))
    vendor_df = vendor_df[~null_mask].copy()

    # Rule C: Detect and quarantine non-positive (<= 0) clinical readings
    neg_mask = vendor_df["test_value"] <= 0
    for _, row in vendor_df[neg_mask].iterrows():
        audit_records.append((
            row["result_id"], "OUT_OF_RANGE_NEGATIVE", "test_value",
            str(row["test_value"]), "QUARANTINED_INVALID_READING"
        ))
    vendor_df = vendor_df[~neg_mask].copy()

    # Rule D: Validate ISO date format (YYYY-MM-DD)
    parsed_dates = pd.to_datetime(vendor_df["collection_date"], format="%Y-%m-%d", errors="coerce")
    bad_date_mask = parsed_dates.isna()
    for _, row in vendor_df[bad_date_mask].iterrows():
        audit_records.append((
            row["result_id"], "MALFORMED_DATE", "collection_date",
            str(row["collection_date"]), "QUARANTINED_BAD_DATE"
        ))
    vendor_df = vendor_df[~bad_date_mask].copy()

    # Rule E: Enforce Referential Integrity against Master Patients
    valid_patients = set(patients_df["patient_id"])
    orphan_mask = ~vendor_df["patient_id"].isin(valid_patients)
    for _, row in vendor_df[orphan_mask].iterrows():
        audit_records.append((
            row["result_id"], "ORPHAN_PATIENT_ID", "patient_id",
            str(row["patient_id"]), "QUARANTINED_FK_VIOLATION"
        ))
    vendor_df = vendor_df[~orphan_mask].copy()

    print(f"[2/4] Validation complete: {len(audit_records):,} anomalous records quarantined; {len(vendor_df):,} records passed schema checks.")

    # 3. CROSS-SOURCE RECONCILIATION
    merged_df = pd.merge(
        vendor_df,
        internal_df[["result_id", "expected_value"]],
        on="result_id",
        how="inner"
    )

    diff_mask = (merged_df["test_value"] - merged_df["expected_value"]).abs() > 0.01
    for _, row in merged_df[diff_mask].iterrows():
        audit_records.append((
            row["result_id"],
            "CROSS_SOURCE_MISMATCH",
            "test_value",
            f"Vendor={row['test_value']} vs Ref={row['expected_value']}",
            f"RECONCILED_TO_{row['expected_value']}"
        ))

    merged_df["final_value"] = np.where(diff_mask, merged_df["expected_value"], merged_df["test_value"])
    merged_df["reconciliation_status"] = np.where(diff_mask, "RECONCILED_FROM_REF", "VERIFIED_MATCH")

    print(f"[3/4] Reconciliation complete: {diff_mask.sum():,} cross-source discrepancies auto-reconciled.")

    # Export local audit log CSV for reporting
    audit_df = pd.DataFrame(
        audit_records,
        columns=["result_id", "issue_type", "field_name", "raw_value", "resolved_action"]
    )
    audit_df.to_csv("data/reconciliation_audit_report.csv", index=False)

    # 4. BATCH LOAD TO MYSQL (TIDB CLOUD)
    conn = get_db_connection()
    cursor = conn.cursor()

    cursor.execute("SET FOREIGN_KEY_CHECKS = 0;")
    cursor.execute("TRUNCATE TABLE lab_results;")
    cursor.execute("TRUNCATE TABLE patients;")
    cursor.execute("TRUNCATE TABLE reconciliation_audit_log;")
    cursor.execute("SET FOREIGN_KEY_CHECKS = 1;")
    conn.commit()

    patient_rows = list(patients_df[["patient_id", "patient_name", "age", "gender"]].itertuples(index=False, name=None))
    batch_insert(
        cursor, conn,
        "INSERT INTO patients (patient_id, patient_name, age, gender) VALUES (%s, %s, %s, %s)",
        patient_rows
    )

    result_rows = list(merged_df[[
        "result_id", "patient_id", "test_code", "final_value",
        "unit", "collection_date", "vendor_source", "reconciliation_status"
    ]].itertuples(index=False, name=None))
    batch_insert(
        cursor, conn,
        """INSERT INTO lab_results
           (result_id, patient_id, test_code, test_value, unit, collection_date, vendor_source, reconciliation_status)
           VALUES (%s, %s, %s, %s, %s, %s, %s, %s)""",
        result_rows
    )

    batch_insert(
        cursor, conn,
        """INSERT INTO reconciliation_audit_log
           (result_id, issue_type, field_name, raw_value, resolved_action)
           VALUES (%s, %s, %s, %s, %s)""",
        audit_records
    )

    cursor.close()
    conn.close()

    elapsed = round(time.time() - start_time, 2)
    print(f"[4/4] Database load complete in {elapsed}s!")
    print("\n=== PIPELINE SUMMARY ===")
    print(f"Total Raw Records Ingested : {raw_count:,}")
    print(f"Quarantined Bad Records    : {len(audit_records) - int(diff_mask.sum()):,}")
    print(f"Auto-Reconciled Mismatches : {int(diff_mask.sum()):,}")
    print(f"Clean Records Loaded to DB : {len(merged_df):,} (100% schema & referential compliance)")

if __name__ == "__main__":
    run_pipeline()