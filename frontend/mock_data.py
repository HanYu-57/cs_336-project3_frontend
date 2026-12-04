"""Curated examples for the 2017 New Jersey mortgage schema; all values are synthetic."""

DENIALS = "How many denied applications list each denial reason?"
INCOME = "What is the average applicant income for owner-occupied applications?"
LOANS = "How many applications have a loan amount greater than the applicant income?"
EMPTY = "Which denial reasons are listed on more than 1,000,000 applications?"

SUGGESTIONS = {
    "Denial reasons": DENIALS,
    "Average income": INCOME,
    "Loan vs. income": LOANS,
}

DENIAL_COUNTS = """SELECT d.denial_reason_name AS denial_reason,
       COUNT(DISTINCT a.application_id) AS applications
FROM application AS a
JOIN application_denial_reason AS r
  ON r.application_id = a.application_id
JOIN denial_reason_codebook AS d
  ON d.denial_reason = r.denial_reason
WHERE a.action_taken = 3
GROUP BY d.denial_reason_name"""

EXAMPLES = {
    DENIALS: (
        DENIAL_COUNTS + "\nORDER BY applications DESC, denial_reason;",
        ["denial_reason", "applications"],
        [["Credit history", 48], ["Debt-to-income ratio", 32],
         ["Collateral", 21], ["Insufficient cash", 12]],
        "Credit history was the most frequently listed reason, appearing on 48 denied "
        "applications. Debt-to-income ratio followed with 32.",
    ),
    INCOME: (
        """SELECT ROUND(AVG(applicant_income_000s) * 1000, 2) AS average_income_usd
FROM application
WHERE owner_occupancy = 1;""",
        ["average_income_usd"], [[84500.0]],
        "Average applicant income for owner-occupied applications was $84,500, "
        "excluding applications with missing income.",
    ),
    LOANS: (
        """SELECT COUNT(*) AS applications
FROM application
WHERE loan_amount_000s > applicant_income_000s;""",
        ["applications"], [[78]],
        "78 applications reported a loan amount greater than the applicant’s income.",
    ),
    EMPTY: (
        DENIAL_COUNTS + "\nHAVING COUNT(DISTINCT a.application_id) > 1000000\n"
        "ORDER BY applications DESC, denial_reason;",
        ["denial_reason", "applications"], [],
        "No denial reason was listed on more than 1,000,000 applications.",
    ),
}
