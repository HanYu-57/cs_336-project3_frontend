\set ON_ERROR_STOP on
-- Run once with Preliminary already loaded. All changes commit together.
BEGIN;
LOCK TABLE Preliminary IN SHARE MODE;

CREATE TABLE "loan_type_codebook" (
  "loan_type" integer PRIMARY KEY,
  "loan_type_name" text UNIQUE NOT NULL
);

CREATE TABLE "property_type_codebook" (
  "property_type" integer PRIMARY KEY,
  "property_type_name" text UNIQUE NOT NULL
);

CREATE TABLE "loan_purpose_codebook" (
  "loan_purpose" integer PRIMARY KEY,
  "loan_purpose_name" text UNIQUE NOT NULL
);

CREATE TABLE "owner_occupancy_codebook" (
  "owner_occupancy" integer PRIMARY KEY,
  "owner_occupancy_name" text UNIQUE NOT NULL
);

CREATE TABLE "preapproval_codebook" (
  "preapproval" integer PRIMARY KEY,
  "preapproval_name" text UNIQUE NOT NULL
);

CREATE TABLE "action_taken_codebook" (
  "action_taken" integer PRIMARY KEY,
  "action_taken_name" text UNIQUE NOT NULL
);

CREATE TABLE "purchaser_type_codebook" (
  "purchaser_type" integer PRIMARY KEY,
  "purchaser_type_name" text UNIQUE NOT NULL
);

CREATE TABLE "hoepa_status_codebook" (
  "hoepa_status" integer PRIMARY KEY,
  "hoepa_status_name" text UNIQUE NOT NULL
);

CREATE TABLE "lien_status_codebook" (
  "lien_status" integer PRIMARY KEY,
  "lien_status_name" text UNIQUE NOT NULL
);

CREATE TABLE "applicant_ethnicity_codebook" (
  "applicant_ethnicity" integer PRIMARY KEY CHECK (applicant_ethnicity BETWEEN 1 AND 4),
  "applicant_ethnicity_name" text UNIQUE NOT NULL
);

CREATE TABLE "co_applicant_ethnicity_codebook" (
  "co_applicant_ethnicity" integer PRIMARY KEY CHECK (co_applicant_ethnicity BETWEEN 1 AND 5),
  "co_applicant_ethnicity_name" text UNIQUE NOT NULL
);

CREATE TABLE "applicant_sex_codebook" (
  "applicant_sex" integer PRIMARY KEY CHECK (applicant_sex BETWEEN 1 AND 4),
  "applicant_sex_name" text UNIQUE NOT NULL
);

CREATE TABLE "co_applicant_sex_codebook" (
  "co_applicant_sex" integer PRIMARY KEY CHECK (co_applicant_sex BETWEEN 1 AND 5),
  "co_applicant_sex_name" text UNIQUE NOT NULL
);

CREATE TABLE "dataset_null_fields" (
  "as_of_year" integer PRIMARY KEY CHECK (as_of_year = 2017),
  "edit_status_name" text CHECK (edit_status_name IS NULL),
  "edit_status" integer CHECK (edit_status IS NULL),
  "sequence_number" integer CHECK (sequence_number IS NULL),
  "application_date_indicator" integer CHECK (application_date_indicator IS NULL)
);

CREATE TABLE "application" (
  "application_id" integer PRIMARY KEY,
  "as_of_year" integer NOT NULL,
  "respondent_id" text NOT NULL,
  "loan_amount_000s" integer,
  "applicant_income_000s" integer,
  "rate_spread" numeric,
  "location_id" integer NOT NULL,
  "agency_code" integer NOT NULL,
  "loan_type" integer NOT NULL,
  "property_type" integer NOT NULL,
  "loan_purpose" integer NOT NULL,
  "owner_occupancy" integer NOT NULL,
  "preapproval" integer NOT NULL,
  "action_taken" integer NOT NULL,
  "purchaser_type" integer NOT NULL,
  "hoepa_status" integer NOT NULL,
  "lien_status" integer NOT NULL,
  "applicant_ethnicity" integer NOT NULL,
  "co_applicant_ethnicity" integer NOT NULL,
  "applicant_sex" integer NOT NULL,
  "co_applicant_sex" integer NOT NULL
);

CREATE TABLE "agency" (
  "agency_code" integer PRIMARY KEY,
  "agency_abbr" text UNIQUE NOT NULL,
  "agency_name" text UNIQUE NOT NULL
);

CREATE TABLE "state" (
  "state_code" integer PRIMARY KEY,
  "state_name" text UNIQUE NOT NULL,
  "state_abbr" text UNIQUE NOT NULL
);

CREATE TABLE "county" (
  "state_code" integer NOT NULL,
  "county_code" integer NOT NULL,
  "county_name" text NOT NULL,
  PRIMARY KEY ("state_code", "county_code")
);

CREATE TABLE "metro" (
  "msamd" integer PRIMARY KEY,
  "msamd_name" text
);

CREATE TABLE "location" (
  "location_id" integer PRIMARY KEY,
  "county_code" integer,
  "msamd" integer,
  "state_code" integer NOT NULL,
  "census_tract_number" text,
  "population" integer,
  "minority_population" numeric,
  "hud_median_family_income" integer,
  "tract_to_msamd_income" numeric,
  "number_of_owner_occupied_units" integer,
  "number_of_1_to_4_family_units" integer
);

CREATE TABLE "race_codebook" (
  "race" integer PRIMARY KEY,
  "race_name" text UNIQUE NOT NULL
);

CREATE TABLE "applicant_race" (
  "application_id" integer NOT NULL,
  "race_number" smallint NOT NULL CHECK (race_number BETWEEN 1 AND 5),
  "race" integer NOT NULL CHECK (race BETWEEN 1 AND 7),
  PRIMARY KEY ("application_id", "race_number")
);

CREATE TABLE "co_applicant_race" (
  "application_id" integer NOT NULL,
  "race_number" smallint NOT NULL CHECK (race_number BETWEEN 1 AND 5),
  "race" integer NOT NULL CHECK (race BETWEEN 1 AND 8),
  PRIMARY KEY ("application_id", "race_number")
);

CREATE TABLE "denial_reason_codebook" (
  "denial_reason" integer PRIMARY KEY,
  "denial_reason_name" text UNIQUE NOT NULL
);

CREATE TABLE "application_denial_reason" (
  "application_id" integer NOT NULL,
  "reason_number" smallint NOT NULL CHECK (reason_number BETWEEN 1 AND 3),
  "denial_reason" integer NOT NULL,
  PRIMARY KEY ("application_id", "reason_number")
);

CREATE UNIQUE INDEX ON "county" ("state_code", "county_name");

CREATE UNIQUE INDEX ON "location" ("county_code", "msamd", "state_code", "census_tract_number", "population", "minority_population", "hud_median_family_income", "tract_to_msamd_income", "number_of_owner_occupied_units", "number_of_1_to_4_family_units") NULLS NOT DISTINCT;

COMMENT ON TABLE "location" IS 'The ten source attributes together identify one location, including matching missing values. Use UNIQUE NULLS NOT DISTINCT on these columns in PostgreSQL.';

COMMENT ON TABLE "applicant_race" IS 'Each application has a required race_number 1 row. Slots 2 through 5 are optional.';

COMMENT ON TABLE "co_applicant_race" IS 'Each application has a required race_number 1 row. Slots 2 through 5 are optional.';

ALTER TABLE "application" ADD FOREIGN KEY ("as_of_year") REFERENCES "dataset_null_fields" ("as_of_year") DEFERRABLE INITIALLY IMMEDIATE;

ALTER TABLE "application" ADD FOREIGN KEY ("location_id") REFERENCES "location" ("location_id") DEFERRABLE INITIALLY IMMEDIATE;

ALTER TABLE "application" ADD FOREIGN KEY ("agency_code") REFERENCES "agency" ("agency_code") DEFERRABLE INITIALLY IMMEDIATE;

ALTER TABLE "application" ADD FOREIGN KEY ("loan_type") REFERENCES "loan_type_codebook" ("loan_type") DEFERRABLE INITIALLY IMMEDIATE;

ALTER TABLE "application" ADD FOREIGN KEY ("property_type") REFERENCES "property_type_codebook" ("property_type") DEFERRABLE INITIALLY IMMEDIATE;

ALTER TABLE "application" ADD FOREIGN KEY ("loan_purpose") REFERENCES "loan_purpose_codebook" ("loan_purpose") DEFERRABLE INITIALLY IMMEDIATE;

ALTER TABLE "application" ADD FOREIGN KEY ("owner_occupancy") REFERENCES "owner_occupancy_codebook" ("owner_occupancy") DEFERRABLE INITIALLY IMMEDIATE;

ALTER TABLE "application" ADD FOREIGN KEY ("preapproval") REFERENCES "preapproval_codebook" ("preapproval") DEFERRABLE INITIALLY IMMEDIATE;

ALTER TABLE "application" ADD FOREIGN KEY ("action_taken") REFERENCES "action_taken_codebook" ("action_taken") DEFERRABLE INITIALLY IMMEDIATE;

ALTER TABLE "application" ADD FOREIGN KEY ("purchaser_type") REFERENCES "purchaser_type_codebook" ("purchaser_type") DEFERRABLE INITIALLY IMMEDIATE;

ALTER TABLE "application" ADD FOREIGN KEY ("hoepa_status") REFERENCES "hoepa_status_codebook" ("hoepa_status") DEFERRABLE INITIALLY IMMEDIATE;

ALTER TABLE "application" ADD FOREIGN KEY ("lien_status") REFERENCES "lien_status_codebook" ("lien_status") DEFERRABLE INITIALLY IMMEDIATE;

ALTER TABLE "application" ADD FOREIGN KEY ("applicant_ethnicity") REFERENCES "applicant_ethnicity_codebook" ("applicant_ethnicity") DEFERRABLE INITIALLY IMMEDIATE;

ALTER TABLE "application" ADD FOREIGN KEY ("co_applicant_ethnicity") REFERENCES "co_applicant_ethnicity_codebook" ("co_applicant_ethnicity") DEFERRABLE INITIALLY IMMEDIATE;

ALTER TABLE "application" ADD FOREIGN KEY ("applicant_sex") REFERENCES "applicant_sex_codebook" ("applicant_sex") DEFERRABLE INITIALLY IMMEDIATE;

ALTER TABLE "application" ADD FOREIGN KEY ("co_applicant_sex") REFERENCES "co_applicant_sex_codebook" ("co_applicant_sex") DEFERRABLE INITIALLY IMMEDIATE;

ALTER TABLE "county" ADD FOREIGN KEY ("state_code") REFERENCES "state" ("state_code") DEFERRABLE INITIALLY IMMEDIATE;

ALTER TABLE "location" ADD FOREIGN KEY ("msamd") REFERENCES "metro" ("msamd") DEFERRABLE INITIALLY IMMEDIATE;

ALTER TABLE "location" ADD FOREIGN KEY ("state_code") REFERENCES "state" ("state_code") DEFERRABLE INITIALLY IMMEDIATE;

ALTER TABLE "location" ADD FOREIGN KEY ("state_code", "county_code") REFERENCES "county" ("state_code", "county_code") DEFERRABLE INITIALLY IMMEDIATE;

ALTER TABLE "applicant_race" ADD FOREIGN KEY ("application_id") REFERENCES "application" ("application_id") DEFERRABLE INITIALLY IMMEDIATE;

ALTER TABLE "applicant_race" ADD FOREIGN KEY ("race") REFERENCES "race_codebook" ("race") DEFERRABLE INITIALLY IMMEDIATE;

ALTER TABLE "co_applicant_race" ADD FOREIGN KEY ("application_id") REFERENCES "application" ("application_id") DEFERRABLE INITIALLY IMMEDIATE;

ALTER TABLE "co_applicant_race" ADD FOREIGN KEY ("race") REFERENCES "race_codebook" ("race") DEFERRABLE INITIALLY IMMEDIATE;

ALTER TABLE "application_denial_reason" ADD FOREIGN KEY ("application_id") REFERENCES "application" ("application_id") DEFERRABLE INITIALLY IMMEDIATE;

ALTER TABLE "application_denial_reason" ADD FOREIGN KEY ("denial_reason") REFERENCES "denial_reason_codebook" ("denial_reason") DEFERRABLE INITIALLY IMMEDIATE;

-- Materialize the typed source once. The original CSV sequence_number is
-- completely NULL and is not an identifier. preliminary.sql creates the
-- required application_id surrogate key when the CSV is loaded.
CREATE TEMP TABLE hmda_typed_source ON COMMIT DROP AS
SELECT
    application_id::integer AS application_id,
    NULLIF(btrim(as_of_year::text), '')::integer AS as_of_year,
    respondent_id::text AS respondent_id,
    agency_name::text AS agency_name,
    agency_abbr::text AS agency_abbr,
    NULLIF(btrim(agency_code::text), '')::integer AS agency_code,
    loan_type_name::text AS loan_type_name,
    NULLIF(btrim(loan_type::text), '')::integer AS loan_type,
    property_type_name::text AS property_type_name,
    NULLIF(btrim(property_type::text), '')::integer AS property_type,
    loan_purpose_name::text AS loan_purpose_name,
    NULLIF(btrim(loan_purpose::text), '')::integer AS loan_purpose,
    owner_occupancy_name::text AS owner_occupancy_name,
    NULLIF(btrim(owner_occupancy::text), '')::integer AS owner_occupancy,
    NULLIF(btrim(loan_amount_000s::text), '')::integer AS loan_amount_000s,
    preapproval_name::text AS preapproval_name,
    NULLIF(btrim(preapproval::text), '')::integer AS preapproval,
    action_taken_name::text AS action_taken_name,
    NULLIF(btrim(action_taken::text), '')::integer AS action_taken,
    msamd_name::text AS msamd_name,
    NULLIF(btrim(msamd::text), '')::integer AS msamd,
    state_name::text AS state_name,
    state_abbr::text AS state_abbr,
    NULLIF(btrim(state_code::text), '')::integer AS state_code,
    county_name::text AS county_name,
    NULLIF(btrim(county_code::text), '')::integer AS county_code,
    census_tract_number::text AS census_tract_number,
    applicant_ethnicity_name::text AS applicant_ethnicity_name,
    NULLIF(btrim(applicant_ethnicity::text), '')::integer AS applicant_ethnicity,
    co_applicant_ethnicity_name::text AS co_applicant_ethnicity_name,
    NULLIF(btrim(co_applicant_ethnicity::text), '')::integer AS co_applicant_ethnicity,
    applicant_race_name_1::text AS applicant_race_name_1,
    NULLIF(btrim(applicant_race_1::text), '')::integer AS applicant_race_1,
    applicant_race_name_2::text AS applicant_race_name_2,
    NULLIF(btrim(applicant_race_2::text), '')::integer AS applicant_race_2,
    applicant_race_name_3::text AS applicant_race_name_3,
    NULLIF(btrim(applicant_race_3::text), '')::integer AS applicant_race_3,
    applicant_race_name_4::text AS applicant_race_name_4,
    NULLIF(btrim(applicant_race_4::text), '')::integer AS applicant_race_4,
    applicant_race_name_5::text AS applicant_race_name_5,
    NULLIF(btrim(applicant_race_5::text), '')::integer AS applicant_race_5,
    co_applicant_race_name_1::text AS co_applicant_race_name_1,
    NULLIF(btrim(co_applicant_race_1::text), '')::integer AS co_applicant_race_1,
    co_applicant_race_name_2::text AS co_applicant_race_name_2,
    NULLIF(btrim(co_applicant_race_2::text), '')::integer AS co_applicant_race_2,
    co_applicant_race_name_3::text AS co_applicant_race_name_3,
    NULLIF(btrim(co_applicant_race_3::text), '')::integer AS co_applicant_race_3,
    co_applicant_race_name_4::text AS co_applicant_race_name_4,
    NULLIF(btrim(co_applicant_race_4::text), '')::integer AS co_applicant_race_4,
    co_applicant_race_name_5::text AS co_applicant_race_name_5,
    NULLIF(btrim(co_applicant_race_5::text), '')::integer AS co_applicant_race_5,
    applicant_sex_name::text AS applicant_sex_name,
    NULLIF(btrim(applicant_sex::text), '')::integer AS applicant_sex,
    co_applicant_sex_name::text AS co_applicant_sex_name,
    NULLIF(btrim(co_applicant_sex::text), '')::integer AS co_applicant_sex,
    NULLIF(btrim(applicant_income_000s::text), '')::integer AS applicant_income_000s,
    purchaser_type_name::text AS purchaser_type_name,
    NULLIF(btrim(purchaser_type::text), '')::integer AS purchaser_type,
    denial_reason_name_1::text AS denial_reason_name_1,
    NULLIF(btrim(denial_reason_1::text), '')::integer AS denial_reason_1,
    denial_reason_name_2::text AS denial_reason_name_2,
    NULLIF(btrim(denial_reason_2::text), '')::integer AS denial_reason_2,
    denial_reason_name_3::text AS denial_reason_name_3,
    NULLIF(btrim(denial_reason_3::text), '')::integer AS denial_reason_3,
    NULLIF(btrim(rate_spread::text), '')::numeric AS rate_spread,
    hoepa_status_name::text AS hoepa_status_name,
    NULLIF(btrim(hoepa_status::text), '')::integer AS hoepa_status,
    lien_status_name::text AS lien_status_name,
    NULLIF(btrim(lien_status::text), '')::integer AS lien_status,
    edit_status_name::text AS edit_status_name,
    NULLIF(btrim(edit_status::text), '')::integer AS edit_status,
    NULLIF(btrim(sequence_number::text), '')::integer AS sequence_number,
    NULLIF(btrim(population::text), '')::integer AS population,
    NULLIF(btrim(minority_population::text), '')::numeric AS minority_population,
    NULLIF(btrim(hud_median_family_income::text), '')::integer AS hud_median_family_income,
    NULLIF(btrim(tract_to_msamd_income::text), '')::numeric AS tract_to_msamd_income,
    NULLIF(btrim(number_of_owner_occupied_units::text), '')::integer AS number_of_owner_occupied_units,
    NULLIF(btrim(number_of_1_to_4_family_units::text), '')::integer AS number_of_1_to_4_family_units,
    NULLIF(btrim(application_date_indicator::text), '')::integer AS application_date_indicator
FROM Preliminary;

INSERT INTO loan_type_codebook (loan_type, loan_type_name)
SELECT DISTINCT loan_type, loan_type_name
FROM pg_temp.hmda_typed_source;

INSERT INTO property_type_codebook (property_type, property_type_name)
SELECT DISTINCT property_type, property_type_name
FROM pg_temp.hmda_typed_source;

INSERT INTO loan_purpose_codebook (loan_purpose, loan_purpose_name)
SELECT DISTINCT loan_purpose, loan_purpose_name
FROM pg_temp.hmda_typed_source;

INSERT INTO owner_occupancy_codebook (owner_occupancy, owner_occupancy_name)
SELECT DISTINCT owner_occupancy, owner_occupancy_name
FROM pg_temp.hmda_typed_source;

INSERT INTO preapproval_codebook (preapproval, preapproval_name)
SELECT DISTINCT preapproval, preapproval_name
FROM pg_temp.hmda_typed_source;

INSERT INTO action_taken_codebook (action_taken, action_taken_name)
SELECT DISTINCT action_taken, action_taken_name
FROM pg_temp.hmda_typed_source;

INSERT INTO purchaser_type_codebook (purchaser_type, purchaser_type_name)
SELECT DISTINCT purchaser_type, purchaser_type_name
FROM pg_temp.hmda_typed_source;

INSERT INTO hoepa_status_codebook (hoepa_status, hoepa_status_name)
SELECT DISTINCT hoepa_status, hoepa_status_name
FROM pg_temp.hmda_typed_source;

INSERT INTO lien_status_codebook (lien_status, lien_status_name)
SELECT DISTINCT lien_status, lien_status_name
FROM pg_temp.hmda_typed_source;

INSERT INTO applicant_ethnicity_codebook (applicant_ethnicity, applicant_ethnicity_name)
SELECT DISTINCT applicant_ethnicity, applicant_ethnicity_name
FROM pg_temp.hmda_typed_source;

INSERT INTO co_applicant_ethnicity_codebook (co_applicant_ethnicity, co_applicant_ethnicity_name)
SELECT DISTINCT co_applicant_ethnicity, co_applicant_ethnicity_name
FROM pg_temp.hmda_typed_source;

INSERT INTO applicant_sex_codebook (applicant_sex, applicant_sex_name)
SELECT DISTINCT applicant_sex, applicant_sex_name
FROM pg_temp.hmda_typed_source;

INSERT INTO co_applicant_sex_codebook (co_applicant_sex, co_applicant_sex_name)
SELECT DISTINCT co_applicant_sex, co_applicant_sex_name
FROM pg_temp.hmda_typed_source;

INSERT INTO agency (agency_code, agency_abbr, agency_name)
SELECT DISTINCT agency_code, agency_abbr, agency_name
FROM pg_temp.hmda_typed_source;

INSERT INTO state (state_code, state_name, state_abbr)
SELECT DISTINCT state_code, state_name, state_abbr
FROM pg_temp.hmda_typed_source;

INSERT INTO county (state_code, county_code, county_name)
SELECT DISTINCT state_code, county_code, county_name
FROM pg_temp.hmda_typed_source WHERE county_code IS NOT NULL;

INSERT INTO metro (msamd, msamd_name)
SELECT DISTINCT msamd, NULLIF(msamd_name, '')
FROM pg_temp.hmda_typed_source WHERE msamd IS NOT NULL;

INSERT INTO dataset_null_fields (as_of_year, edit_status_name, edit_status, sequence_number, application_date_indicator)
SELECT DISTINCT as_of_year, NULLIF(edit_status_name, ''), edit_status, NULL::integer, application_date_indicator
FROM pg_temp.hmda_typed_source;

-- Rank identical location tuples together, including matching NULL positions.
CREATE TEMP TABLE ranked_locations ON COMMIT DROP AS
SELECT application_id,
       (dense_rank() OVER (ORDER BY county_code, msamd, state_code, census_tract_number, population, minority_population, hud_median_family_income, tract_to_msamd_income, number_of_owner_occupied_units, number_of_1_to_4_family_units))::integer AS location_id,
       county_code, msamd, state_code, census_tract_number, population, minority_population, hud_median_family_income, tract_to_msamd_income, number_of_owner_occupied_units, number_of_1_to_4_family_units
FROM (SELECT application_id, county_code, msamd, state_code, NULLIF(census_tract_number, '') AS census_tract_number, population, minority_population, hud_median_family_income, tract_to_msamd_income, number_of_owner_occupied_units, number_of_1_to_4_family_units
      FROM pg_temp.hmda_typed_source) AS source_locations;

INSERT INTO location (location_id, county_code, msamd, state_code, census_tract_number, population, minority_population, hud_median_family_income, tract_to_msamd_income, number_of_owner_occupied_units, number_of_1_to_4_family_units)
SELECT DISTINCT location_id, county_code, msamd, state_code, census_tract_number, population, minority_population, hud_median_family_income, tract_to_msamd_income, number_of_owner_occupied_units, number_of_1_to_4_family_units
FROM ranked_locations;

CREATE TEMP TABLE source_application (application_id, as_of_year, respondent_id, loan_amount_000s, applicant_income_000s, rate_spread, location_id, agency_code, loan_type, property_type, loan_purpose, owner_occupancy, preapproval, action_taken, purchaser_type, hoepa_status, lien_status, applicant_ethnicity, co_applicant_ethnicity, applicant_sex, co_applicant_sex) ON COMMIT DROP AS
SELECT r.application_id, p.as_of_year, p.respondent_id, p.loan_amount_000s, p.applicant_income_000s, p.rate_spread, r.location_id, p.agency_code, p.loan_type, p.property_type, p.loan_purpose, p.owner_occupancy, p.preapproval, p.action_taken, p.purchaser_type, p.hoepa_status, p.lien_status, p.applicant_ethnicity, p.co_applicant_ethnicity, p.applicant_sex, p.co_applicant_sex
FROM pg_temp.hmda_typed_source AS p JOIN ranked_locations AS r ON r.application_id = p.application_id;
CREATE INDEX ON source_application (application_id);
ANALYZE source_application;

INSERT INTO application (application_id, as_of_year, respondent_id, loan_amount_000s, applicant_income_000s, rate_spread, location_id, agency_code, loan_type, property_type, loan_purpose, owner_occupancy, preapproval, action_taken, purchaser_type, hoepa_status, lien_status, applicant_ethnicity, co_applicant_ethnicity, applicant_sex, co_applicant_sex)
SELECT application_id, as_of_year, respondent_id, loan_amount_000s,
       applicant_income_000s, rate_spread, location_id, agency_code,
       loan_type, property_type, loan_purpose, owner_occupancy, preapproval,
       action_taken, purchaser_type, hoepa_status, lien_status,
       applicant_ethnicity, co_applicant_ethnicity, applicant_sex,
       co_applicant_sex
FROM source_application;

CREATE TEMP TABLE source_race ON COMMIT DROP AS
SELECT application_id, 'applicant_race' AS role, 1 AS slot,
       applicant_race_1 AS code, applicant_race_name_1 AS label
FROM pg_temp.hmda_typed_source WHERE applicant_race_1 IS NOT NULL
UNION ALL
SELECT application_id, 'applicant_race' AS role, 2 AS slot,
       applicant_race_2 AS code, applicant_race_name_2 AS label
FROM pg_temp.hmda_typed_source WHERE applicant_race_2 IS NOT NULL
UNION ALL
SELECT application_id, 'applicant_race' AS role, 3 AS slot,
       applicant_race_3 AS code, applicant_race_name_3 AS label
FROM pg_temp.hmda_typed_source WHERE applicant_race_3 IS NOT NULL
UNION ALL
SELECT application_id, 'applicant_race' AS role, 4 AS slot,
       applicant_race_4 AS code, applicant_race_name_4 AS label
FROM pg_temp.hmda_typed_source WHERE applicant_race_4 IS NOT NULL
UNION ALL
SELECT application_id, 'applicant_race' AS role, 5 AS slot,
       applicant_race_5 AS code, applicant_race_name_5 AS label
FROM pg_temp.hmda_typed_source WHERE applicant_race_5 IS NOT NULL
UNION ALL
SELECT application_id, 'co_applicant_race' AS role, 1 AS slot,
       co_applicant_race_1 AS code, co_applicant_race_name_1 AS label
FROM pg_temp.hmda_typed_source WHERE co_applicant_race_1 IS NOT NULL
UNION ALL
SELECT application_id, 'co_applicant_race' AS role, 2 AS slot,
       co_applicant_race_2 AS code, co_applicant_race_name_2 AS label
FROM pg_temp.hmda_typed_source WHERE co_applicant_race_2 IS NOT NULL
UNION ALL
SELECT application_id, 'co_applicant_race' AS role, 3 AS slot,
       co_applicant_race_3 AS code, co_applicant_race_name_3 AS label
FROM pg_temp.hmda_typed_source WHERE co_applicant_race_3 IS NOT NULL
UNION ALL
SELECT application_id, 'co_applicant_race' AS role, 4 AS slot,
       co_applicant_race_4 AS code, co_applicant_race_name_4 AS label
FROM pg_temp.hmda_typed_source WHERE co_applicant_race_4 IS NOT NULL
UNION ALL
SELECT application_id, 'co_applicant_race' AS role, 5 AS slot,
       co_applicant_race_5 AS code, co_applicant_race_name_5 AS label
FROM pg_temp.hmda_typed_source WHERE co_applicant_race_5 IS NOT NULL;

INSERT INTO race_codebook (race, race_name)
SELECT DISTINCT code, label FROM source_race;

CREATE INDEX ON source_race (application_id);
ANALYZE source_race;

INSERT INTO applicant_race (application_id, race_number, race)
SELECT application_id, slot, code
FROM source_race
WHERE role = 'applicant_race';

INSERT INTO co_applicant_race (application_id, race_number, race)
SELECT application_id, slot, code
FROM source_race
WHERE role = 'co_applicant_race';

CREATE TEMP TABLE source_denial_reason ON COMMIT DROP AS
SELECT application_id, 'denial_reason' AS role, 1 AS slot,
       denial_reason_1 AS code, denial_reason_name_1 AS label
FROM pg_temp.hmda_typed_source WHERE denial_reason_1 IS NOT NULL
UNION ALL
SELECT application_id, 'denial_reason' AS role, 2 AS slot,
       denial_reason_2 AS code, denial_reason_name_2 AS label
FROM pg_temp.hmda_typed_source WHERE denial_reason_2 IS NOT NULL
UNION ALL
SELECT application_id, 'denial_reason' AS role, 3 AS slot,
       denial_reason_3 AS code, denial_reason_name_3 AS label
FROM pg_temp.hmda_typed_source WHERE denial_reason_3 IS NOT NULL;

INSERT INTO denial_reason_codebook (denial_reason, denial_reason_name)
SELECT DISTINCT code, label FROM source_denial_reason;

CREATE INDEX ON source_denial_reason (application_id);
ANALYZE source_denial_reason;

INSERT INTO application_denial_reason (application_id, reason_number, denial_reason)
SELECT application_id, slot, code
FROM source_denial_reason;

DO $verify$
BEGIN
  IF (SELECT count(*) FROM application)
       <> (SELECT count(*) FROM pg_temp.hmda_typed_source)
     OR (SELECT count(*) FROM location)
       <> (SELECT count(DISTINCT ROW(county_code, msamd, state_code,
              census_tract_number, population, minority_population,
              hud_median_family_income, tract_to_msamd_income,
              number_of_owner_occupied_units,
              number_of_1_to_4_family_units))
           FROM pg_temp.hmda_typed_source)
     OR (SELECT count(*) FROM applicant_race)
       <> (SELECT count(*) FROM source_race WHERE role = 'applicant_race')
     OR (SELECT count(*) FROM co_applicant_race)
       <> (SELECT count(*) FROM source_race WHERE role = 'co_applicant_race')
     OR (SELECT count(*) FROM application_denial_reason)
       <> (SELECT count(*) FROM source_denial_reason) THEN
    RAISE EXCEPTION 'Normalization row-count verification failed';
  END IF;
END;
$verify$;
COMMIT;
