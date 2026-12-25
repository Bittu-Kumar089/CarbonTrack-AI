"""Generate the sample activity history and business metrics used for seeding.

The figures are synthetic, modelled on the Central Steel Plant GHG workbook
(pellet plant, DRI, SMS, rolling mill; coal, gas, oils, purchased power and steam).

The random generator is seeded, so running this again gives byte-identical
CSVs. Only re-run it if you want the data to tell a different story.

    python scripts/generate_seed_data.py
"""
import calendar
import csv
import random
from datetime import date
from pathlib import Path

OUT_DIR = Path(__file__).resolve().parent.parent / "backend" / "seed_data"

YEARS = (2024, 2025, 2026)
FACILITY_BY_ACTIVITY = {
    "bituminous_coal": "Central Steel Plant - DRI",
    "natural_gas": "Central Steel Plant - Pellet Plant",
    "fuel_oil": "Central Steel Plant - Rolling Mill",
    "lpg": "Central Steel Plant - SMS",
    "diesel": "Central Steel Plant - Pellet Plant",
    "limestone": "Central Steel Plant - Pellet Plant",
    "refrigerant_r410a": "Central Steel Plant - Admin Buildings",
    "grid_electricity": "Central Steel Plant - EAF",
    "purchased_steam": "Central Steel Plant - Utilities (WDU)",
}
BASE_MONTHLY_OUTPUT_T = 45_000
ANNUAL_OUTPUT_GROWTH = 0.04

# Output dips through the monsoon (Jul-Aug) and picks up towards year end.
SEASONALITY = [1.02, 0.98, 1.04, 1.00, 1.01, 0.97, 0.92, 0.93, 0.98, 1.03, 1.04, 1.06]

# How much of each input the plant uses per tonne of steel, by year.
# The story: coal and furnace oil come down as the DRI kilns get tuned and the
# rolling mill switches to gas, while grid electricity goes up because more of
# the melting moves to the electric arc furnace.
USE_PER_TONNE = {
    "bituminous_coal":  {2024: 0.580, 2025: 0.565, 2026: 0.540},  # t / t steel
    "natural_gas":      {2024: 0.071, 2025: 0.070, 2026: 0.072},  # kNm3 / t
    "fuel_oil":         {2024: 5.5,   2025: 5.0,   2026: 4.2},    # L / t
    "lpg":              {2024: 0.90,  2025: 0.90,  2026: 0.88},   # kg / t
    "diesel":           {2024: 4.0,   2025: 3.9,   2026: 3.8},    # L / t
    "limestone":        {2024: 0.200, 2025: 0.200, 2026: 0.195},  # t / t
    "grid_electricity": {2024: 310,   2025: 318,   2026: 335},    # kWh / t
    "purchased_steam":  {2024: 0.45,  2025: 0.44,  2026: 0.43},   # GJ / t
}
DECIMALS = {
    "bituminous_coal": 1, "natural_gas": 1, "fuel_oil": 0, "lpg": 0,
    "diesel": 0, "limestone": 1, "grid_electricity": 0, "purchased_steam": 1,
}
SOURCE_DOCUMENT = {
    "bituminous_coal": "Weighbridge receipts",
    "natural_gas": "Gas utility invoice",
    "fuel_oil": "Fuel issue register",
    "lpg": "Cylinder purchase invoices",
    "diesel": "Fuel issue register",
    "limestone": "Flux consumption log",
    "grid_electricity": "DISCOM monthly bill",
    "purchased_steam": "Steam meter reading",
}

# Refrigerant top-ups aren't tied to output - they happen when a unit is
# serviced, or when something leaks.
REFRIGERANT_TOP_UPS = {
    (2024, 4): (18, "Scheduled chiller service"),
    (2024, 10): (22, "Scheduled chiller service"),
    (2025, 3): (15, "Scheduled chiller service"),
    (2025, 5): (140, "Control-room chiller leak - compressor replaced"),
    (2025, 11): (20, "Scheduled chiller service"),
    (2026, 4): (16, "Scheduled chiller service"),
    (2026, 9): (24, "Scheduled chiller service"),
}

BASE_HEADCOUNT = 3150


def _round(value: float, decimals: int):
    rounded = round(value, decimals)
    return int(rounded) if decimals == 0 else rounded


def build_rows():
    rng = random.Random(2024)
    activity_rows, metric_rows = [], []

    for year in YEARS:
        growth = (1 + ANNUAL_OUTPUT_GROWTH) ** (year - YEARS[0])
        for month in range(1, 13):
            output_t = round(BASE_MONTHLY_OUTPUT_T * growth * SEASONALITY[month - 1] * rng.uniform(0.97, 1.03))
            month_end = date(year, month, calendar.monthrange(year, month)[1])
            months_elapsed = (year - YEARS[0]) * 12 + (month - 1)

            metric_rows.append({
                "metric_date": month_end.isoformat(),
                "metric_name": "Tons of Steel Produced",
                "value": output_t,
                "unit": "t",
                "aggregation": "sum",
            })
            metric_rows.append({
                "metric_date": month_end.isoformat(),
                "metric_name": "Employees",
                "value": BASE_HEADCOUNT + months_elapsed * 6 + rng.randint(-8, 8),
                "unit": "employee",
                "aggregation": "average",
            })

            # Monthly readings are booked against the middle of the month.
            activity_date = date(year, month, 15).isoformat()
            for code, usage in USE_PER_TONNE.items():
                quantity = output_t * usage[year] * rng.uniform(0.96, 1.04)
                activity_rows.append({
                    "activity_code": code,
                    "activity_date": activity_date,
                    "quantity": _round(quantity, DECIMALS[code]),
                    "facility": FACILITY_BY_ACTIVITY[code],
                    "notes": SOURCE_DOCUMENT[code],
                })

            if (year, month) in REFRIGERANT_TOP_UPS:
                kg, note = REFRIGERANT_TOP_UPS[(year, month)]
                activity_rows.append({
                    "activity_code": "refrigerant_r410a",
                    "activity_date": activity_date,
                    "quantity": kg,
                    "facility": FACILITY_BY_ACTIVITY["refrigerant_r410a"],
                    "notes": note,
                })

    return activity_rows, metric_rows


def write_csv(path: Path, rows: list[dict]) -> None:
    with open(path, "w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0].keys()), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def main() -> None:
    activity_rows, metric_rows = build_rows()
    write_csv(OUT_DIR / "activity_data.csv", activity_rows)
    write_csv(OUT_DIR / "business_metrics.csv", metric_rows)
    print(f"Wrote {len(activity_rows)} activity rows and {len(metric_rows)} metric rows to {OUT_DIR}")


if __name__ == "__main__":
    main()
