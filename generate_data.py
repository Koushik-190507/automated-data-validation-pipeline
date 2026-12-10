import os
import numpy as np
import pandas as pd

os.makedirs("data", exist_ok=True)

def generate_clinical_feeds(n_records=52000):
    np.random.seed(42)

    # 1. Master Patient Dimension Dataset (12,000 patients)
    patient_ids = [f"PAT-{10000 + i}" for i in range(12000)]
    patients_df = pd.DataFrame({
        "patient_id": patient_ids,
        "patient_name": [f"Patient_{i}" for i in range(12000)],
        "age": np.random.randint(18, 85, size=12000),
        "gender": np.random.choice(["M", "F", "O"], size=12000, p=[0.48, 0.49, 0.03])
    })

    # 2. Internal Verified Reference Feed (52,000 records)
    test_catalog = {
        "GLU-FAST": ("mg/dL", 70.0, 140.0),
        "HBA1C": ("%", 4.5, 9.5),
        "CHOL-TOT": ("mg/dL", 130.0, 260.0),
        "TSH-01": ("mIU/L", 0.4, 5.5),
        "CBC-HGB": ("g/dL", 11.5, 17.5)
    }
    codes = list(test_catalog.keys())

    result_ids = [f"RES-{100000 + i}" for i in range(n_records)]
    chosen_codes = np.random.choice(codes, size=n_records)
    expected_values = [round(np.random.uniform(test_catalog[c][1], test_catalog[c][2]), 2) for c in chosen_codes]
    units = [test_catalog[c][0] for c in chosen_codes]
    dates = pd.date_range("2026-01-01", "2026-11-30", periods=n_records).strftime("%Y-%m-%d")

    internal_ref_df = pd.DataFrame({
        "result_id": result_ids,
        "patient_id": np.random.choice(patient_ids, size=n_records),
        "test_code": chosen_codes,
        "expected_value": expected_values,
        "unit": units,
        "collection_date": dates
    })

    # 3. Messy External Vendor Feed (with injected anomalies to test validation)
    vendor_df = internal_ref_df.rename(columns={"expected_value": "test_value"}).copy()
    vendor_df["vendor_source"] = np.random.choice(["Vendor_Alpha", "Vendor_Beta"], size=n_records)

    # Inject realistic data errors (~1.7% of records):
    vendor_df.loc[0:249, "test_value"] = np.nan                  # 250 missing/null values
    vendor_df.loc[250:399, "test_value"] = -99.0                 # 150 invalid negative readings
    vendor_df.loc[400:649, "test_value"] += 12.5                 # 250 value discrepancies vs internal ref
    vendor_df.loc[650:699, "collection_date"] = "2026/99/99"     # 50 malformed dates
    duplicates = vendor_df.iloc[1000:1200].copy()                # 200 duplicate result_ids
    vendor_df = pd.concat([vendor_df, duplicates], ignore_index=True)

    patients_df.to_csv("data/master_patients.csv", index=False)
    internal_ref_df.to_csv("data/internal_reference_feed.csv", index=False)
    vendor_df.to_csv("data/vendor_lab_feed_raw.csv", index=False)

    print(f"Generated master_patients.csv: {len(patients_df):,} rows")
    print(f"Generated internal_reference_feed.csv: {len(internal_ref_df):,} rows")
    print(f"Generated vendor_lab_feed_raw.csv: {len(vendor_df):,} rows (includes injected duplicates, nulls, bad dates & mismatches)")

if __name__ == "__main__":
    generate_clinical_feeds(52000)