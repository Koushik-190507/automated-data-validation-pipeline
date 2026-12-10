-- Query 1: Quarantine & Reconciliation Breakdown by Issue Type
SELECT 
    issue_type,
    CASE 
        WHEN resolved_action LIKE 'RECONCILED_TO_%' THEN 'AUTO_RECONCILED_TO_REF'
        ELSE resolved_action 
    END AS action_summary,
    COUNT(*) AS record_count,
    ROUND(COUNT(*) * 100.0 / SUM(COUNT(*)) OVER (), 2) AS pct_of_total_issues
FROM reconciliation_audit_log
GROUP BY issue_type, action_summary
ORDER BY record_count DESC;

-- Query 2: Vendor Data Quality Scorecard (Inner Join + Conditional Aggregation)
SELECT 
    lr.vendor_source,
    COUNT(lr.result_id) AS total_loaded_records,
    SUM(CASE WHEN lr.reconciliation_status = 'VERIFIED_MATCH' THEN 1 ELSE 0 END) AS exact_matches,
    SUM(CASE WHEN lr.reconciliation_status = 'RECONCILED_FROM_REF' THEN 1 ELSE 0 END) AS auto_reconciled,
    ROUND(
        SUM(CASE WHEN lr.reconciliation_status = 'VERIFIED_MATCH' THEN 1 ELSE 0 END) * 100.0 / COUNT(lr.result_id),
        2
    ) AS first_pass_accuracy_pct
FROM lab_results lr
INNER JOIN patients p ON lr.patient_id = p.patient_id
GROUP BY lr.vendor_source;

-- Query 3: Clinical Test Summary & Average Turnaround/Values by Assay
SELECT 
    test_code,
    unit,
    COUNT(*) AS completed_tests,
    ROUND(MIN(test_value), 2) AS min_val,
    ROUND(AVG(test_value), 2) AS avg_val,
    ROUND(MAX(test_value), 2) AS max_val
FROM lab_results
GROUP BY test_code, unit
ORDER BY completed_tests DESC;