-- KUCCPS degree programme cut-off database
-- Run with: sqlite3 kuccps_cutoffs.sqlite3 < kuccps_cutoffs_schema.sql
PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS programmes (
    programme_code TEXT PRIMARY KEY,
    institution TEXT NOT NULL,
    programme_name TEXT NOT NULL,
    programme_group TEXT NOT NULL,
    rank INTEGER NOT NULL
);

CREATE TABLE IF NOT EXISTS programme_cutoffs (
    programme_code TEXT NOT NULL,
    year INTEGER NOT NULL CHECK (year BETWEEN 2018 AND 2024),
    raw_cutoff REAL,
    cutoff_points REAL,
    was_imputed INTEGER NOT NULL DEFAULT 0 CHECK (was_imputed IN (0,1)),
    PRIMARY KEY (programme_code, year),
    FOREIGN KEY (programme_code) REFERENCES programmes(programme_code)
);

CREATE INDEX IF NOT EXISTS idx_programme_group ON programmes(programme_group);
CREATE INDEX IF NOT EXISTS idx_cutoff_year ON programme_cutoffs(year);
CREATE INDEX IF NOT EXISTS idx_institution ON programmes(institution);

-- The cutoff_points field already applies the agreed missing-value rule:
-- a missing university cutoff is replaced by the highest valid cutoff
-- among universities in the same programme group and year.


-- KMTC programme and campus eligibility data
CREATE TABLE IF NOT EXISTS kmtc_programmes (
    programme_code TEXT PRIMARY KEY,
    campus TEXT NOT NULL,
    programme_name TEXT NOT NULL,
    min_mean_grade TEXT NOT NULL,
    min_mean_points INTEGER NOT NULL,
    requirements_json TEXT NOT NULL,
    requirements_text TEXT,
    source_page INTEGER,
    source_document TEXT NOT NULL DEFAULT 'KMTC Programmes PDF'
);
CREATE INDEX IF NOT EXISTS idx_kmtc_name ON kmtc_programmes(programme_name);
CREATE INDEX IF NOT EXISTS idx_kmtc_campus ON kmtc_programmes(campus);

-- TVET minimum qualification rules and optional institution listings
CREATE TABLE IF NOT EXISTS tvet_rules (
    rule_id INTEGER PRIMARY KEY AUTOINCREMENT,
    programme_name TEXT NOT NULL,
    level TEXT NOT NULL CHECK(level IN ('Diploma','Certificate')),
    variant TEXT NOT NULL DEFAULT '',
    min_mean_grade TEXT NOT NULL,
    min_mean_points INTEGER NOT NULL,
    requirements_json TEXT NOT NULL,
    source_document TEXT NOT NULL,
    source_year INTEGER NOT NULL,
    notes TEXT DEFAULT ''
);
CREATE INDEX IF NOT EXISTS idx_tvet_rule_name ON tvet_rules(programme_name);
CREATE INDEX IF NOT EXISTS idx_tvet_rule_level ON tvet_rules(level);

CREATE TABLE IF NOT EXISTS tvet_institution_options (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    rule_id INTEGER NOT NULL,
    programme_code TEXT NOT NULL,
    institution_name TEXT NOT NULL,
    listed_programme_name TEXT NOT NULL,
    legacy_mean_grade TEXT,
    legacy_requirements_text TEXT,
    source_page INTEGER,
    source_year INTEGER NOT NULL DEFAULT 2020,
    FOREIGN KEY (rule_id) REFERENCES tvet_rules(rule_id)
);
CREATE INDEX IF NOT EXISTS idx_tvet_options_rule ON tvet_institution_options(rule_id);
CREATE INDEX IF NOT EXISTS idx_tvet_options_institution ON tvet_institution_options(institution_name);
