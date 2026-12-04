"""Presentation types for measures with known semantics in the mortgage schema."""
from decimal import Decimal, InvalidOperation

import pandas as pd


# The response has no PostgreSQL type metadata. Unknown aliases stay as supplied.
USD_MEASURES = {
    "average_income_usd": "Average income (USD)",
    "loan_amount_000s": "Loan amount (USD thousands)",
    "applicant_income_000s": "Applicant income (USD thousands)",
    "hud_median_family_income": "HUD median family income (USD)",
}
NUMERIC_MEASURES = set(USD_MEASURES) | {
    "applications", "count", "avg", "sum", "rate_spread", "population",
    "minority_population", "tract_to_msamd_income", "number_of_owner_occupied_units",
    "number_of_1_to_4_family_units",
}


def _grid_number(value):
    if pd.isna(value):
        return None
    exact = Decimal(str(value))
    number = float(exact)
    # The browser grid uses JavaScript numbers. Preserve the source text when
    # conversion would change the value or cross the safe integer boundary.
    if not exact.is_finite() or abs(exact) > 2**53 - 1 or Decimal(str(number)) != exact:
        raise ValueError("Not exactly representable for display")
    return int(exact) if exact == exact.to_integral_value() else number


def display_frame(source):
    frame = source.copy()
    # Arrow requires unique field names. Reserve existing names before adding
    # suffixes so a real column called "count (2)" is never overwritten.
    reserved = set(source.columns)
    names = []
    seen = set()
    for name in source.columns:
        label = name
        suffix = 1
        if name in seen:
            while label in reserved or label in seen:
                suffix += 1
                label = f"{name} ({suffix})"
        names.append(label)
        seen.add(label)
    frame.columns = names
    for name, label in zip(source.columns, names):
        if name not in NUMERIC_MEASURES:
            continue
        try:
            values = [_grid_number(value) for value in frame[label]]
        except (InvalidOperation, ValueError, OverflowError):
            # A mixed or imprecise column stays readable without dropping cells.
            frame[label] = frame[label].astype("string")
            continue
        dtype = "Float64" if any(isinstance(v, float) for v in values) else "Int64"
        frame[label] = pd.array(values, dtype=dtype)
    return frame
