PRAGMA foreign_keys = ON;

CREATE TABLE metro (
    cbsa_code TEXT PRIMARY KEY CHECK(length(cbsa_code) = 5),
    latest_acs_name TEXT NOT NULL
);
CREATE TABLE zillow_region (
    zillow_region_id TEXT PRIMARY KEY,
    region_name TEXT NOT NULL,
    state_name TEXT,
    source_metadata_json TEXT NOT NULL
);
CREATE TABLE geography_crosswalk (
    zillow_region_id TEXT NOT NULL REFERENCES zillow_region,
    cbsa_code TEXT NOT NULL REFERENCES metro,
    valid_from_year INTEGER NOT NULL,
    valid_to_year INTEGER NOT NULL CHECK(valid_to_year >= valid_from_year),
    review_status TEXT NOT NULL,
    geography_screen_pass INTEGER NOT NULL CHECK(geography_screen_pass IN (0,1)),
    old_area_retained_fraction REAL NOT NULL CHECK(old_area_retained_fraction BETWEEN 0 AND 1.000001),
    new_area_from_old_fraction REAL NOT NULL CHECK(new_area_from_old_fraction BETWEEN 0 AND 1.000001),
    source_metadata_json TEXT NOT NULL,
    PRIMARY KEY(zillow_region_id, valid_from_year)
);
CREATE TABLE income_annual (
    cbsa_code TEXT NOT NULL REFERENCES metro,
    year INTEGER NOT NULL CHECK(year IN (2019,2021,2022,2023,2024)),
    acs_name TEXT NOT NULL,
    median_household_income REAL CHECK(median_household_income > 0),
    income_moe REAL CHECK(income_moe >= 0),
    acs_geo_id TEXT NOT NULL,
    income_status TEXT NOT NULL,
    PRIMARY KEY(cbsa_code, year)
);
CREATE TABLE mortgage_annual (
    year INTEGER PRIMARY KEY CHECK(year BETWEEN 2019 AND 2024),
    mortgage_rate_pct REAL NOT NULL CHECK(mortgage_rate_pct BETWEEN 0 AND 100),
    mortgage_rate_decimal REAL NOT NULL CHECK(mortgage_rate_decimal BETWEEN 0 AND 1),
    monthly_rate_decimal REAL NOT NULL CHECK(monthly_rate_decimal BETWEEN 0 AND 1),
    weeks_observed INTEGER NOT NULL CHECK(weeks_observed > 0),
    weeks_missing INTEGER NOT NULL CHECK(weeks_missing >= 0),
    source_rows INTEGER NOT NULL,
    first_observation_date TEXT NOT NULL,
    last_observation_date TEXT NOT NULL,
    CHECK(source_rows = weeks_observed + weeks_missing)
);
CREATE TABLE provisional_sample (
    zillow_region_id TEXT PRIMARY KEY REFERENCES zillow_region,
    source_metadata_json TEXT NOT NULL
);
CREATE TABLE unmatched_geography (
    zillow_region_id TEXT PRIMARY KEY REFERENCES zillow_region,
    reason TEXT NOT NULL
);
CREATE TABLE housing_annual (
    zillow_region_id TEXT NOT NULL REFERENCES zillow_region,
    year INTEGER NOT NULL CHECK(year BETWEEN 2019 AND 2024),
    region_name TEXT NOT NULL,
    state_name TEXT,
    cbsa_code TEXT REFERENCES metro,
    home_value REAL CHECK(home_value > 0),
    monthly_rent REAL CHECK(monthly_rent > 0),
    home_months_observed INTEGER NOT NULL CHECK(home_months_observed BETWEEN 0 AND 12),
    rent_months_observed INTEGER NOT NULL CHECK(rent_months_observed BETWEEN 0 AND 12),
    housing_source TEXT NOT NULL,
    complete_housing INTEGER NOT NULL CHECK(complete_housing IN (0,1)),
    mapping_status TEXT NOT NULL,
    mapping_candidates_for_cbsa_year INTEGER NOT NULL,
    geography_screen_pass INTEGER NOT NULL CHECK(geography_screen_pass IN (0,1)),
    screened_candidates_for_cbsa_year INTEGER NOT NULL,
    in_provisional_sample INTEGER NOT NULL CHECK(in_provisional_sample IN (0,1)),
    metadata_review_required INTEGER NOT NULL CHECK(metadata_review_required IN (0,1)),
    PRIMARY KEY(zillow_region_id,year),
    CHECK(home_months_observed >= 10 OR home_value IS NULL),
    CHECK(rent_months_observed >= 10 OR monthly_rent IS NULL)
);
CREATE INDEX housing_cbsa_year ON housing_annual(cbsa_code,year);
CREATE UNIQUE INDEX unique_screened_housing_cbsa_year ON housing_annual(cbsa_code,year)
    WHERE geography_screen_pass=1 AND screened_candidates_for_cbsa_year=1;

-- Integrated inputs for Tina's metrics. No affordability indicator is calculated here.
CREATE TABLE affordability (
    zillow_region_id TEXT NOT NULL,
    year INTEGER NOT NULL,
    region_name TEXT NOT NULL,
    state_name TEXT,
    cbsa_code TEXT REFERENCES metro,
    home_value REAL,
    monthly_rent REAL,
    home_months_observed INTEGER NOT NULL,
    rent_months_observed INTEGER NOT NULL,
    median_household_income REAL,
    income_moe REAL,
    mortgage_rate_pct REAL NOT NULL,
    mortgage_rate_decimal REAL NOT NULL,
    monthly_rate_decimal REAL NOT NULL,
    weeks_observed INTEGER NOT NULL,
    housing_source TEXT NOT NULL,
    mapping_status TEXT NOT NULL,
    income_status TEXT NOT NULL,
    mapping_candidates_for_cbsa_year INTEGER NOT NULL,
    geography_screen_pass INTEGER NOT NULL,
    screened_candidates_for_cbsa_year INTEGER NOT NULL,
    complete_inputs INTEGER NOT NULL,
    analysis_eligible INTEGER NOT NULL,
    in_provisional_sample INTEGER NOT NULL,
    sample_status TEXT NOT NULL DEFAULT 'provisional',
    geography_finalized INTEGER NOT NULL DEFAULT 0 CHECK(geography_finalized=0),
    exclusion_reasons TEXT NOT NULL,
    PRIMARY KEY(zillow_region_id,year),
    FOREIGN KEY(zillow_region_id,year) REFERENCES housing_annual,
    FOREIGN KEY(year) REFERENCES mortgage_annual,
    CHECK(year <> 2020 OR median_household_income IS NULL),
    CHECK(year <> 2020 OR income_moe IS NULL)
);
CREATE INDEX affordability_cbsa_year ON affordability(cbsa_code,year);
CREATE INDEX affordability_sample ON affordability(in_provisional_sample,year,analysis_eligible);

CREATE VIEW housing_cbsa_annual AS
    SELECT * FROM housing_annual
    WHERE geography_screen_pass=1 AND screened_candidates_for_cbsa_year=1;
CREATE VIEW analysis_sample AS
    SELECT * FROM affordability
    WHERE in_provisional_sample=1 AND analysis_eligible=1 AND year<>2020;
CREATE VIEW selected_sample_all_years AS
    SELECT * FROM affordability WHERE in_provisional_sample=1;
CREATE TABLE pipeline_metadata (key TEXT PRIMARY KEY, value TEXT NOT NULL);
