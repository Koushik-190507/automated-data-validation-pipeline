CREATE DATABASE IF NOT EXISTS labcorp_etl_db;
USE labcorp_etl_db;

DROP TABLE IF EXISTS lab_results;
DROP TABLE IF EXISTS patients;
DROP TABLE IF EXISTS reconciliation_audit_log;

-- 1. Master Patient Dimension Table (3NF Normalized)
CREATE TABLE patients (
    patient_id VARCHAR(20) PRIMARY KEY,
    patient_name VARCHAR(100) NOT NULL,
    age INT NOT NULL,
    gender ENUM('M', 'F', 'O') NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- 2. Validated & Reconciled Lab Results Fact Table
CREATE TABLE lab_results (
    result_id VARCHAR(25) PRIMARY KEY,
    patient_id VARCHAR(20) NOT NULL,
    test_code VARCHAR(20) NOT NULL,
    test_value DECIMAL(10, 2) NOT NULL,
    unit VARCHAR(20) NOT NULL,
    collection_date DATE NOT NULL,
    vendor_source VARCHAR(50) NOT NULL,
    reconciliation_status VARCHAR(30) NOT NULL,
    FOREIGN KEY (patient_id) REFERENCES patients(patient_id),
    INDEX idx_test_code (test_code),
    INDEX idx_collection_date (collection_date)
);

-- 3. Audit Trail Table for Quarantined & Reconciled Records
CREATE TABLE reconciliation_audit_log (
    audit_id INT AUTO_INCREMENT PRIMARY KEY,
    result_id VARCHAR(25),
    issue_type VARCHAR(50) NOT NULL,
    field_name VARCHAR(50),
    raw_value VARCHAR(100),
    resolved_action VARCHAR(100) NOT NULL,
    logged_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);