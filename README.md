# Automated Clinical Data Validation & Reconciliation Pipeline

An end-to-end Python + MySQL ETL pipeline designed for regulated healthcare and diagnostic data workflows. Ingests **52,200+ multi-source vendor laboratory records**, enforces schema and referential integrity rules, cross-reconciles numeric discrepancies against an internal reference feed, logs every anomaly to an audit trail, and batch-loads compliant records into a 3NF-normalized MySQL database.

## Architecture & Pipeline Stages
1. **Synthetic Clinical Feed Generator (`generate_data.py`):** Produces 12,000 master patient records, 52,000 internal reference assay readings, and 52,200 external vendor records containing realistic defects (duplicates, nulls, negative readings, malformed ISO dates, and value mismatches).
2. **Normalized Database Schema (`schema.sql` & `init_db.py`):** Deploys a 3NF MySQL schema (`patients`, `lab_results`, and `reconciliation_audit_log`) with primary/foreign key constraints and composite/column indexes on `test_code` and `collection_date`.
3. **Validation & Reconciliation Engine (`etl_pipeline.py`):**
   - Quarantines **650 defective records** (250 nulls, 200 duplicates, 150 non-positive values, 50 malformed dates) into `reconciliation_audit_log`.
   - Auto-reconciles **250 cross-source discrepancies** (`|vendor - ref| > 0.01`) against internal reference values.
   - Batch-loads **51,550 validated records** (`100%` schema & referential compliance) via parameterized `executemany` chunks.
4. **SQL Audit & Vendor Scorecard (`sql_audit_queries.sql` & `run_audit_queries.py`):** Evaluates defect distribution using window functions, computes vendor first-pass accuracy (`~99.5%`), and summarizes assay ranges across 5 clinical test codes (`HBA1C`, `TSH-01`, `CBC-HGB`, `GLU-FAST`, `CHOL-TOT`).

## Quickstart
```bash
python -m venv venv
.\venv\Scripts\Activate.ps1
pip install -r requirements.txt
# Configure DB_HOST, DB_PORT, DB_USER, DB_PASSWORD in .env
python init_db.py
python generate_data.py
python etl_pipeline.py
python run_audit_queries.py