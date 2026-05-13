import csv
import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator


SCHEMA = """
CREATE TABLE IF NOT EXISTS leads (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    platform TEXT NOT NULL,
    profile_url TEXT NOT NULL,
    pme_name TEXT,
    whatsapp TEXT,
    activity_domain TEXT,
    location TEXT,
    followers INTEGER,
    bio TEXT,
    scrape_status TEXT NOT NULL DEFAULT 'ok',
    scraped_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(platform, profile_url),
    UNIQUE(whatsapp)
);

CREATE INDEX IF NOT EXISTS idx_leads_platform ON leads(platform);
CREATE INDEX IF NOT EXISTS idx_leads_domain ON leads(activity_domain);

CREATE TABLE IF NOT EXISTS visited (
    platform TEXT NOT NULL,
    profile_url TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'visited',
    visited_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY(platform, profile_url)
);

CREATE TABLE IF NOT EXISTS candidates (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    source TEXT NOT NULL,
    candidate_type TEXT NOT NULL,
    name TEXT NOT NULL,
    activity_domain TEXT,
    location TEXT,
    profile_url TEXT,
    source_url TEXT,
    priority INTEGER NOT NULL DEFAULT 50,
    status TEXT NOT NULL DEFAULT 'pending',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(source, name, location)
);

CREATE INDEX IF NOT EXISTS idx_candidates_status_priority
ON candidates(status, priority DESC);

CREATE TABLE IF NOT EXISTS maps_businesses (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    sector TEXT,
    zone TEXT,
    category TEXT,
    address TEXT,
    phone TEXT,
    website TEXT,
    rating REAL,
    review_count INTEGER,
    maps_url TEXT,
    search_query TEXT,
    popularity_score INTEGER NOT NULL DEFAULT 0,
    raw_text TEXT,
    status TEXT NOT NULL DEFAULT 'collected',
    first_seen_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(maps_url),
    UNIQUE(name, zone, phone)
);

CREATE INDEX IF NOT EXISTS idx_maps_businesses_zone
ON maps_businesses(zone);

CREATE INDEX IF NOT EXISTS idx_maps_businesses_sector
ON maps_businesses(sector);

CREATE INDEX IF NOT EXISTS idx_maps_businesses_popularity
ON maps_businesses(popularity_score DESC);

CREATE TABLE IF NOT EXISTS maps_search_progress (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    query TEXT NOT NULL UNIQUE,
    sector TEXT,
    zone TEXT,
    status TEXT NOT NULL DEFAULT 'pending',
    found_count INTEGER NOT NULL DEFAULT 0,
    saved_count INTEGER NOT NULL DEFAULT 0,
    last_error TEXT,
    started_at TIMESTAMP,
    finished_at TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_maps_search_progress_status
ON maps_search_progress(status, updated_at);

CREATE TABLE IF NOT EXISTS scrape_errors (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    platform TEXT,
    profile_url TEXT,
    error_type TEXT NOT NULL,
    message TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS action_log (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    platform TEXT,
    action_type TEXT NOT NULL,
    url TEXT,
    status TEXT NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_action_log_created_at
ON action_log(created_at);
"""


class LeadStore:
    def __init__(self, db_path: str | Path = "data/leads.sqlite") -> None:
        self.db_path = Path(db_path)
        self.init_db()

    def init_db(self) -> None:
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        with sqlite3.connect(self.db_path) as conn:
            conn.executescript(SCHEMA)
            self._ensure_column(conn, "candidates", "profile_url", "TEXT")
            self._ensure_column(conn, "maps_businesses", "raw_text", "TEXT")

    @contextmanager
    def connect(self) -> Iterator[sqlite3.Connection]:
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        try:
            yield conn
            conn.commit()
        finally:
            conn.close()

    def save_lead(self, lead: dict) -> bool:
        try:
            with self.connect() as conn:
                conn.execute(
                    """
                    INSERT INTO leads
                    (platform, profile_url, pme_name, whatsapp, activity_domain,
                     location, followers, bio, scrape_status)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        lead.get("platform"),
                        lead.get("profile_url"),
                        lead.get("pme_name"),
                        lead.get("whatsapp"),
                        lead.get("activity_domain"),
                        lead.get("location"),
                        lead.get("followers"),
                        lead.get("bio"),
                        lead.get("scrape_status", "ok"),
                    ),
                )
            return True
        except sqlite3.IntegrityError:
            return False

    def _update_candidate_profile_url(self, candidate: dict) -> None:
        profile_url = candidate.get("profile_url")
        if not profile_url:
            return
        with self.connect() as conn:
            conn.execute(
                """
                UPDATE candidates
                SET profile_url=?, updated_at=CURRENT_TIMESTAMP
                WHERE source=? AND name=? AND location IS ?
                """,
                (
                    profile_url,
                    candidate.get("source"),
                    candidate.get("name"),
                    candidate.get("location"),
                ),
            )

    def is_visited(self, platform: str, profile_url: str) -> bool:
        with self.connect() as conn:
            row = conn.execute(
                "SELECT 1 FROM visited WHERE platform=? AND profile_url=?",
                (platform, profile_url),
            ).fetchone()
            return row is not None

    def mark_visited(self, platform: str, profile_url: str, status: str = "visited") -> None:
        with self.connect() as conn:
            conn.execute(
                """
                INSERT INTO visited (platform, profile_url, status)
                VALUES (?, ?, ?)
                ON CONFLICT(platform, profile_url) DO UPDATE SET
                    status=excluded.status,
                    visited_at=CURRENT_TIMESTAMP
                """,
                (platform, profile_url, status),
            )

    def save_candidate(self, candidate: dict) -> bool:
        try:
            with self.connect() as conn:
                conn.execute(
                    """
                    INSERT INTO candidates
                    (source, candidate_type, name, activity_domain, location,
                     profile_url, source_url, priority)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        candidate.get("source"),
                        candidate.get("candidate_type"),
                        candidate.get("name"),
                        candidate.get("activity_domain"),
                        candidate.get("location"),
                        candidate.get("profile_url"),
                        candidate.get("source_url"),
                        candidate.get("priority", 50),
                    ),
                )
            return True
        except sqlite3.IntegrityError:
            self._update_candidate_profile_url(candidate)
            return False

    def save_maps_business(self, business: dict) -> bool:
        values = (
            business.get("name"),
            business.get("sector"),
            business.get("zone"),
            business.get("category"),
            business.get("address"),
            business.get("phone"),
            business.get("website"),
            business.get("rating"),
            business.get("review_count"),
            business.get("maps_url"),
            business.get("search_query"),
            int(business.get("popularity_score") or 0),
            business.get("raw_text"),
            business.get("status", "collected"),
        )
        try:
            with self.connect() as conn:
                existing = conn.execute(
                    "SELECT 1 FROM maps_businesses WHERE maps_url IS ?",
                    (business.get("maps_url"),),
                ).fetchone()
                conn.execute(
                    """
                    INSERT INTO maps_businesses
                    (name, sector, zone, category, address, phone, website, rating,
                     review_count, maps_url, search_query, popularity_score, raw_text, status)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    ON CONFLICT(maps_url) DO UPDATE SET
                        sector=COALESCE(excluded.sector, maps_businesses.sector),
                        zone=COALESCE(excluded.zone, maps_businesses.zone),
                        category=COALESCE(excluded.category, maps_businesses.category),
                        address=COALESCE(excluded.address, maps_businesses.address),
                        phone=COALESCE(excluded.phone, maps_businesses.phone),
                        website=COALESCE(excluded.website, maps_businesses.website),
                        rating=COALESCE(excluded.rating, maps_businesses.rating),
                        review_count=COALESCE(excluded.review_count, maps_businesses.review_count),
                        search_query=COALESCE(excluded.search_query, maps_businesses.search_query),
                        popularity_score=MAX(excluded.popularity_score, maps_businesses.popularity_score),
                        raw_text=COALESCE(excluded.raw_text, maps_businesses.raw_text),
                        status=excluded.status,
                        updated_at=CURRENT_TIMESTAMP
                    """,
                    values,
                )
                return existing is None
        except sqlite3.IntegrityError:
            with self.connect() as conn:
                conn.execute(
                    """
                    UPDATE maps_businesses
                    SET maps_url=COALESCE(?, maps_url),
                        website=COALESCE(?, website),
                        rating=COALESCE(?, rating),
                        review_count=COALESCE(?, review_count),
                        popularity_score=MAX(?, popularity_score),
                        raw_text=COALESCE(?, raw_text),
                        updated_at=CURRENT_TIMESTAMP
                    WHERE name=? AND zone IS ? AND phone IS ?
                    """,
                    (
                        business.get("maps_url"),
                        business.get("website"),
                        business.get("rating"),
                        business.get("review_count"),
                        int(business.get("popularity_score") or 0),
                        business.get("raw_text"),
                        business.get("name"),
                        business.get("zone"),
                        business.get("phone"),
                    ),
                )
            return False

    def upsert_maps_search(
        self,
        query: str,
        sector: str | None = None,
        zone: str | None = None,
        status: str = "pending",
        found_count: int = 0,
        saved_count: int = 0,
        last_error: str | None = None,
    ) -> None:
        with self.connect() as conn:
            conn.execute(
                """
                INSERT INTO maps_search_progress
                (query, sector, zone, status, found_count, saved_count, last_error, started_at, finished_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, CURRENT_TIMESTAMP, CASE WHEN ? IN ('done', 'failed') THEN CURRENT_TIMESTAMP ELSE NULL END)
                ON CONFLICT(query) DO UPDATE SET
                    sector=excluded.sector,
                    zone=excluded.zone,
                    status=excluded.status,
                    found_count=excluded.found_count,
                    saved_count=excluded.saved_count,
                    last_error=excluded.last_error,
                    finished_at=CASE WHEN excluded.status IN ('done', 'failed') THEN CURRENT_TIMESTAMP ELSE maps_search_progress.finished_at END,
                    updated_at=CURRENT_TIMESTAMP
                """,
                (query, sector, zone, status, found_count, saved_count, last_error, status),
            )

    def count_maps_businesses(self) -> dict[str, int]:
        with self.connect() as conn:
            total = conn.execute("SELECT COUNT(*) AS n FROM maps_businesses").fetchone()["n"]
            with_phone = conn.execute(
                "SELECT COUNT(*) AS n FROM maps_businesses WHERE phone IS NOT NULL AND phone != ''"
            ).fetchone()["n"]
            popular = conn.execute(
                "SELECT COUNT(*) AS n FROM maps_businesses WHERE review_count >= 20 AND rating >= 4"
            ).fetchone()["n"]
            return {"total": int(total), "with_phone": int(with_phone), "popular": int(popular)}

    def export_maps_businesses_csv(
        self,
        output_path: str | Path = "data/exports/maps_businesses.csv",
    ) -> int:
        output = Path(output_path)
        output.parent.mkdir(parents=True, exist_ok=True)

        with self.connect() as conn:
            rows = conn.execute(
                """
                SELECT name, sector, zone, category, address, phone, website,
                       rating, review_count, maps_url, search_query,
                       popularity_score, status, first_seen_at, updated_at
                FROM maps_businesses
                ORDER BY popularity_score DESC, updated_at DESC
                """
            ).fetchall()

        if not rows:
            return 0

        with output.open("w", newline="", encoding="utf-8") as file:
            writer = csv.DictWriter(file, fieldnames=rows[0].keys())
            writer.writeheader()
            for row in rows:
                writer.writerow(dict(row))

        return len(rows)

    def _ensure_column(
        self,
        conn: sqlite3.Connection,
        table_name: str,
        column_name: str,
        column_type: str,
    ) -> None:
        columns = {
            row[1]
            for row in conn.execute(f"PRAGMA table_info({table_name})").fetchall()
        }
        if column_name not in columns:
            conn.execute(f"ALTER TABLE {table_name} ADD COLUMN {column_name} {column_type}")

    def next_candidates(self, limit: int = 10, source: str | None = None) -> list[dict]:
        with self.connect() as conn:
            source_filter = "AND source=?" if source else ""
            params = (source, limit) if source else (limit,)
            rows = conn.execute(
                f"""
                SELECT * FROM candidates
                WHERE status='pending'
                {source_filter}
                ORDER BY priority DESC, created_at ASC
                LIMIT ?
                """,
                params,
            ).fetchall()
            return [dict(row) for row in rows]

    def mark_candidate_status(self, candidate_id: int, status: str) -> None:
        with self.connect() as conn:
            conn.execute(
                """
                UPDATE candidates
                SET status=?, updated_at=CURRENT_TIMESTAMP
                WHERE id=?
                """,
                (status, candidate_id),
            )

    def save_error(
        self,
        error_type: str,
        message: str,
        platform: str | None = None,
        profile_url: str | None = None,
    ) -> None:
        with self.connect() as conn:
            conn.execute(
                """
                INSERT INTO scrape_errors (platform, profile_url, error_type, message)
                VALUES (?, ?, ?, ?)
                """,
                (platform, profile_url, error_type, message),
            )

    def log_action(
        self,
        platform: str | None,
        action_type: str,
        url: str | None,
        status: str,
    ) -> None:
        with self.connect() as conn:
            conn.execute(
                """
                INSERT INTO action_log (platform, action_type, url, status)
                VALUES (?, ?, ?, ?)
                """,
                (platform, action_type, url, status),
            )

    def count_actions_today(self) -> int:
        with self.connect() as conn:
            row = conn.execute(
                """
                SELECT COUNT(*) AS n
                FROM action_log
                WHERE date(created_at) = date('now')
                """
            ).fetchone()
            return int(row["n"])

    def count_leads(self) -> dict[str, int]:
        with self.connect() as conn:
            rows = conn.execute(
                "SELECT platform, COUNT(*) AS n FROM leads GROUP BY platform"
            ).fetchall()
            return {row["platform"]: row["n"] for row in rows}

    def export_csv(self, output_path: str | Path = "data/leads.csv") -> int:
        output = Path(output_path)
        output.parent.mkdir(parents=True, exist_ok=True)

        with self.connect() as conn:
            rows = conn.execute("SELECT * FROM leads ORDER BY scraped_at DESC").fetchall()

        if not rows:
            return 0

        with output.open("w", newline="", encoding="utf-8") as file:
            writer = csv.DictWriter(file, fieldnames=rows[0].keys())
            writer.writeheader()
            for row in rows:
                writer.writerow(dict(row))

        return len(rows)
