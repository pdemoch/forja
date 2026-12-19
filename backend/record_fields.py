from datetime import date
from decimal import Decimal, InvalidOperation

from fastapi import HTTPException
from pydantic import BaseModel, Field


class Record(BaseModel):
    fields: dict[str, str]
    revision: int = Field(default=0, ge=0)


def validate_fields(page, values):
    allowed = {f["id"]: f for f in page["fields"]}
    if set(values) != set(allowed) or not values[page["fields"][0]["id"]].strip():
        raise HTTPException(422, "Preencha o primeiro campo e confira os demais.")
    for key, value in values.items():
        kind = allowed[key]["type"]
        try:
            if len(value) > 240:
                raise ValueError()
            if value and kind == "number":
                number = Decimal(value)
                if not number.is_finite() or abs(number) > Decimal("1e12"):
                    raise ValueError()
            if value and kind == "date":
                date.fromisoformat(value)
        except (ValueError, InvalidOperation, ArithmeticError):
            raise HTTPException(
                422, "Revise o campo " + allowed[key]["label"] + "."
            ) from None
    return {k: v.strip() for k, v in values.items()}
