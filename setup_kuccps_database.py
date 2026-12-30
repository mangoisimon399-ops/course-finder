"""Create and populate the KUCCPS database, including university, KMTC and TVET data.

Keep this script, the four CSV files, and the SQLite database in the same folder.
Run: python setup_kuccps_database.py
"""
import csv
import sqlite3
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
DB_FILE = BASE_DIR / "kuccps_cutoffs.sqlite3"

CSV_FILES = {
    "degrees": BASE_DIR / "kuccps_degree_cutoffs.csv",
    "kmtc": BASE_DIR / "kmtc_programmes.csv",
    "tvet_rules": BASE_DIR / "tvet_rules.csv",
    "tvet_options": BASE_DIR / "tvet_institution_options.csv",
}

SCHEMA = """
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

CREATE TABLE IF NOT EXISTS kmtc_programmes (
    programme_code TEXT PRIMARY KEY, campus TEXT NOT NULL, programme_name TEXT NOT NULL,
    min_mean_grade TEXT NOT NULL, min_mean_points INTEGER NOT NULL, requirements_json TEXT NOT NULL,
    requirements_text TEXT, source_page INTEGER,
    source_document TEXT NOT NULL DEFAULT 'KMTC Programmes PDF'
);
CREATE INDEX IF NOT EXISTS idx_kmtc_name ON kmtc_programmes(programme_name);
CREATE INDEX IF NOT EXISTS idx_kmtc_campus ON kmtc_programmes(campus);

CREATE TABLE IF NOT EXISTS tvet_rules (
    rule_id INTEGER PRIMARY KEY AUTOINCREMENT, programme_name TEXT NOT NULL,
    level TEXT NOT NULL CHECK(level IN ('Diploma','Certificate')), variant TEXT NOT NULL DEFAULT '',
    min_mean_grade TEXT NOT NULL, min_mean_points INTEGER NOT NULL, requirements_json TEXT NOT NULL,
    source_document TEXT NOT NULL, source_year INTEGER NOT NULL, notes TEXT DEFAULT ''
);
CREATE INDEX IF NOT EXISTS idx_tvet_rule_name ON tvet_rules(programme_name);
CREATE INDEX IF NOT EXISTS idx_tvet_rule_level ON tvet_rules(level);

CREATE TABLE IF NOT EXISTS tvet_institution_options (
    id INTEGER PRIMARY KEY AUTOINCREMENT, rule_id INTEGER NOT NULL, programme_code TEXT NOT NULL,
    institution_name TEXT NOT NULL, listed_programme_name TEXT NOT NULL, legacy_mean_grade TEXT,
    legacy_requirements_text TEXT, source_page INTEGER, source_year INTEGER NOT NULL DEFAULT 2020,
    FOREIGN KEY(rule_id) REFERENCES tvet_rules(rule_id)
);
CREATE INDEX IF NOT EXISTS idx_tvet_options_rule ON tvet_institution_options(rule_id);
CREATE INDEX IF NOT EXISTS idx_tvet_options_institution ON tvet_institution_options(institution_name);
"""


def read_csv(path):
    if not path.exists():
        raise FileNotFoundError(f"Missing {path.name}. Keep all data CSV files beside this script.")
    with path.open("r", newline="", encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def main():
    for path in CSV_FILES.values():
        if not path.exists():
            raise FileNotFoundError(f"Missing {path.name}. Keep all four CSV files beside this script.")

    with sqlite3.connect(DB_FILE) as conn:
        conn.execute("PRAGMA foreign_keys = ON")
        conn.executescript(SCHEMA)

        # Clear dependent records before their parent records.
        conn.execute("DELETE FROM programme_cutoffs")
        conn.execute("DELETE FROM programmes")
        conn.execute("DELETE FROM tvet_institution_options")
        conn.execute("DELETE FROM tvet_rules")
        conn.execute("DELETE FROM kmtc_programmes")

        degree_rows = read_csv(CSV_FILES["degrees"])
        programmes = {}
        cutoffs = []
        for row in degree_rows:
            code = row["programme_code"].strip()
            programmes[code] = (
                code, row["institution"].strip(), row["programme_name"].strip(),
                row["programme_group"].strip(), int(row["rank"])
            )
            cutoffs.append((
                code, int(row["year"]),
                float(row["raw_cutoff"]) if row["raw_cutoff"] else None,
                float(row["cutoff_points"]) if row["cutoff_points"] else None,
                int(row["was_imputed"])
            ))
        conn.executemany("INSERT INTO programmes VALUES (?, ?, ?, ?, ?)", programmes.values())
        conn.executemany("INSERT INTO programme_cutoffs VALUES (?, ?, ?, ?, ?)", cutoffs)

        kmtc_rows = read_csv(CSV_FILES["kmtc"])
        conn.executemany("""
            INSERT INTO kmtc_programmes
            (programme_code,campus,programme_name,min_mean_grade,min_mean_points,
             requirements_json,requirements_text,source_page,source_document)
            VALUES (?,?,?,?,?,?,?,?,?)
        """, [(
            r["programme_code"], r["campus"], r["programme_name"], r["min_mean_grade"],
            int(r["min_mean_points"]), r["requirements_json"], r["requirements_text"],
            int(r["source_page"]) if r["source_page"] else None, r["source_document"]
        ) for r in kmtc_rows])

        tvet_rule_rows = read_csv(CSV_FILES["tvet_rules"])
        conn.executemany("""
            INSERT INTO tvet_rules
            (rule_id,programme_name,level,variant,min_mean_grade,min_mean_points,
             requirements_json,source_document,source_year,notes)
            VALUES (?,?,?,?,?,?,?,?,?,?)
        """, [(
            int(r["rule_id"]), r["programme_name"], r["level"], r["variant"],
            r["min_mean_grade"], int(r["min_mean_points"]), r["requirements_json"],
            r["source_document"], int(r["source_year"]), r["notes"]
        ) for r in tvet_rule_rows])

        tvet_option_rows = read_csv(CSV_FILES["tvet_options"])
        conn.executemany("""
            INSERT INTO tvet_institution_options
            (id,rule_id,programme_code,institution_name,listed_programme_name,
             legacy_mean_grade,legacy_requirements_text,source_page,source_year)
            VALUES (?,?,?,?,?,?,?,?,?)
        """, [(
            int(r["id"]), int(r["rule_id"]), r["programme_code"], r["institution_name"],
            r["listed_programme_name"], r["legacy_mean_grade"], r["legacy_requirements_text"],
            int(r["source_page"]) if r["source_page"] else None, int(r["source_year"])
        ) for r in tvet_option_rows])

        conn.commit()
        counts = {
            "University programme entries": conn.execute("SELECT COUNT(*) FROM programmes").fetchone()[0],
            "University cut-off records": conn.execute("SELECT COUNT(*) FROM programme_cutoffs").fetchone()[0],
            "KMTC campus/programme entries": conn.execute("SELECT COUNT(*) FROM kmtc_programmes").fetchone()[0],
            "TVET qualification rules": conn.execute("SELECT COUNT(*) FROM tvet_rules").fetchone()[0],
            "TVET institution options": conn.execute("SELECT COUNT(*) FROM tvet_institution_options").fetchone()[0],
        }

    print(f"Database created: {DB_FILE}")
    for label, count in counts.items():
        print(f"{label}: {count:,}")


if __name__ == "__main__":
    main()
