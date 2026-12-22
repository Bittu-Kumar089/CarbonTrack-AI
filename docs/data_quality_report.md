
# CarbonTrack AI – Data Quality Report

## 1. Dataset Overview

Source file: GHG Sheet.xlsx

The workbook contains three sheets:

| Scope | Records |
|---|---:|
| Scope 1 | 123 |
| Scope 2 | 18 |
| Scope 3 | 120 |
| Total | 261 |

## 2. Arithmetic Validation

Each record was checked using the source workbook's calculation:

Emissions = Activity Quantity × Emission Factor

| Scope | Total Records | Passed | Failed |
|---|---:|---:|---:|
| Scope 1 | 123 | 123 | 0 |
| Scope 2 | 18 | 18 | 0 |
| Scope 3 | 120 | 120 | 0 |
| Total | 261 | 261 | 0 |

All 261 records passed the arithmetic validation with a difference below 0.01 tCO2.

Note: Arithmetic consistency does not independently establish the scientific accuracy of emission factors or their units.

## 3. Unit Compatibility Review

### Scope 1

- Total records: 123
- Consistent unit labels: 34
- Records requiring unit review: 89

The review identified combinations where the activity unit and emission-factor denominator labels differ.

Examples:
- KL with tCO2/Nm3
- tonnes with tCO2/KL
- kNm3 with tCO2/Nm3

These records are flagged for source verification. No automatic unit conversion or correction was applied.

### Scope 2 and Scope 3

- Scope 2 records: 18
- Scope 3 records: 120
- Total records requiring source unit-label verification: 138

The source workbook uses a generic emission factor label, tCO2/unit. The denominator unit requires verification against the original factor documentation.

## 4. Missing Values

The combined dataset contains missing values because Scope 1, Scope 2 and Scope 3 have different column structures.

Missing values were not automatically filled or replaced. Original source values were preserved.

## 5. Date and Period Limitations

- Scope 3 contains monthly records from 2024.
- Scope 1 contains Q1/Q2 labels but no confirmed calendar year.
- Scope 2 contains Q1/Q2 labels but no confirmed calendar year.
- Emission-factor effective dates were not supplied in the workbook.

No missing calendar years or factor-validity dates were invented.

## 6. Validation Summary

- 261 records inspected.
- 261 arithmetic checks passed.
- 0 arithmetic mismatches.
- 89 Scope 1 records flagged for unit review.
- 138 Scope 2 and Scope 3 records flagged for source unit-label verification.
- Original source data preserved.

## 7. Conclusion

The dataset passed arithmetic validation. However, unit compatibility and emission-factor source metadata require further verification before treating every calculated emission as independently validated.

The validation report is stored at:

data/processed/validation_report.csv
