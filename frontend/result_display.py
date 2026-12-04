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
    for name in NUMERIC_MEASURES.intersection(source.columns):
        try:
            values = [_grid_number(value) for value in source[name]]
        except (InvalidOperation, ValueError, OverflowError):
            # A mixed or imprecise column stays readable without dropping cells.
            frame[name] = source[name].astype("string")
            continue
        dtype = "Float64" if any(isinstance(v, float) for v in values) else "Int64"
        frame[name] = pd.array(values, dtype=dtype)
    return frame
