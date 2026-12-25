"""Just enough unit handling to stop '2 kL' of diesel being saved as '2 L'.

Activity data is always stored in the unit defined on the activity. If a
caller sends a different but convertible unit we convert it; anything else is
rejected rather than guessed.
"""
from backend.errors import UnitMismatchError

_ALIASES = {
    "l": "L", "litre": "L", "litres": "L", "liter": "L", "liters": "L",
    "kl": "kL", "kilolitre": "kL", "kiloliter": "kL",
    "kwh": "kWh", "mwh": "MWh", "gwh": "GWh",
    "t": "t", "tonne": "t", "tonnes": "t", "ton": "t", "tons": "t",
    "kg": "kg",
    "nm3": "Nm3", "knm3": "kNm3", "m3": "m3",
    "mj": "MJ", "gj": "GJ", "tj": "TJ",
}

# (from, to) -> how many `to` units are in one `from` unit
_CONVERSIONS = {
    ("kL", "L"): 1_000,
    ("MWh", "kWh"): 1_000,
    ("GWh", "MWh"): 1_000,
    ("GWh", "kWh"): 1_000_000,
    ("t", "kg"): 1_000,
    ("kNm3", "Nm3"): 1_000,
    ("TJ", "GJ"): 1_000,
    ("GJ", "MJ"): 1_000,
}


def normalise(unit: str) -> str:
    cleaned = unit.strip().replace("³", "3")
    return _ALIASES.get(cleaned.lower(), cleaned)


def convert(quantity: float, from_unit: str, to_unit: str) -> float:
    source, target = normalise(from_unit), normalise(to_unit)
    if source == target:
        return quantity
    if (source, target) in _CONVERSIONS:
        return round(quantity * _CONVERSIONS[(source, target)], 6)
    if (target, source) in _CONVERSIONS:
        return round(quantity / _CONVERSIONS[(target, source)], 6)
    raise UnitMismatchError(
        f"Can't convert {from_unit} to {to_unit}. Please submit the quantity in {to_unit}."
    )
