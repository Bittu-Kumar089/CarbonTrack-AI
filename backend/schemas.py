"""Request bodies. Responses are plain dicts built in serializers.py."""
from datetime import date
from typing import Literal

from pydantic import AliasChoices, BaseModel, Field, field_validator, model_validator


class EmissionCreate(BaseModel):
    activity_id: int
    activity_date: date
    quantity: float = Field(gt=0, description="Activity data, e.g. litres of diesel")
    unit: str | None = Field(
        default=None,
        description="Optional. Defaults to the activity's unit; kL->L, MWh->kWh, t->kg etc. are converted.",
    )
    facility: str | None = Field(default=None, max_length=120)
    notes: str | None = Field(default=None, max_length=500)
    entered_by: str = Field(min_length=1, max_length=80)

    @field_validator("unit", "facility", "notes", mode="before")
    @classmethod
    def blank_to_none(cls, value):
        if isinstance(value, str):
            return value.strip() or None
        return value

    @field_validator("activity_date")
    @classmethod
    def not_in_future(cls, value: date) -> date:
        if value > date.today():
            raise ValueError("activity date can't be in the future")
        return value

    model_config = {
        "json_schema_extra": {
            "example": {
                "activity_id": 4,
                "activity_date": "2026-06-15",
                "quantity": 1200,
                "facility": "Central Steel Plant",
                "notes": "Fuel issue register #4471",
                "entered_by": "priya.sharma",
            }
        }
    }


class EmissionOverride(BaseModel):
    quantity: float | None = Field(default=None, gt=0)
    activity_date: date | None = None
    co2e_kg: float | None = Field(default=None, ge=0, description="Manual kgCO2e figure that replaces the calculated one")
    reason: str = Field(min_length=5, max_length=500)
    changed_by: str = Field(min_length=1, max_length=80)

    @model_validator(mode="after")
    def something_to_change(self):
        if self.quantity is None and self.activity_date is None and self.co2e_kg is None:
            raise ValueError("provide at least one of quantity, activity_date or co2e_kg")
        if self.activity_date and self.activity_date > date.today():
            raise ValueError("activity date can't be in the future")
        return self


class OverrideRevert(BaseModel):
    reason: str = Field(min_length=5, max_length=500)
    changed_by: str = Field(min_length=1, max_length=80)


class RecalculateRequest(BaseModel):
    activity_id: int
    date_from: date
    date_to: date | None = None
    reason: str = Field(min_length=5, max_length=500)
    changed_by: str = Field(min_length=1, max_length=80)


class FactorCreate(BaseModel):
    activity_id: int
    co2e_per_unit: float = Field(ge=0, description="kgCO2e per unit of activity")
    source: str = Field(min_length=2, max_length=200)
    valid_from: date
    valid_to: date | None = None
    notes: str | None = Field(default=None, max_length=500)
    created_by: str = Field(min_length=1, max_length=80)

    @model_validator(mode="after")
    def window_is_valid(self):
        if self.valid_to and self.valid_to < self.valid_from:
            raise ValueError("valid_to can't be before valid_from")
        return self


class BusinessMetricCreate(BaseModel):
    # Accept "date" as an alias for metric_date.
    metric_date: date = Field(validation_alias=AliasChoices("metric_date", "date"))
    metric_name: str = Field(min_length=2, max_length=120)
    value: float = Field(ge=0)
    unit: str = Field(min_length=1, max_length=30)
    aggregation: Literal["sum", "average"] = "sum"
    entered_by: str = Field(default="system", min_length=1, max_length=80)

    @field_validator("metric_name", "unit", mode="before")
    @classmethod
    def strip(cls, value):
        return value.strip() if isinstance(value, str) else value

    model_config = {
        "json_schema_extra": {
            "example": {
                "date": "2024-12-31",
                "metric_name": "Tons of Steel Produced",
                "value": 50000,
                "unit": "t",
                "aggregation": "sum",
                "entered_by": "priya.sharma",
            }
        }
    }
