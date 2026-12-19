-- UNFOUND Sale Radar SQLite Schema
PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS brands (
    brand_id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    slug TEXT NOT NULL UNIQUE,
    official_website TEXT NOT NULL,
    category TEXT NOT NULL,
    city TEXT NOT NULL,
    state TEXT NOT NULL,
    latitude REAL,
    longitude REAL,
    craft_heritage TEXT DEFAULT '',
    verified_by_unfound INTEGER NOT NULL DEFAULT 1,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS products (
    product_id TEXT PRIMARY KEY,
    brand_id TEXT NOT NULL,
    title TEXT NOT NULL,
    category TEXT NOT NULL,
    official_product_url TEXT NOT NULL,
    official_image_url TEXT NOT NULL,
    currency TEXT NOT NULL DEFAULT 'INR',
    sku TEXT DEFAULT '',
    updated_at TEXT NOT NULL,
    FOREIGN KEY (brand_id) REFERENCES brands (brand_id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS offers (
    offer_id TEXT PRIMARY KEY,
    brand_id TEXT NOT NULL,
    product_id TEXT NOT NULL UNIQUE,
    original_price REAL,
    sale_price REAL,
    currency TEXT NOT NULL DEFAULT 'INR',
    discount_percentage REAL NOT NULL DEFAULT 0.0,
    official_product_url TEXT NOT NULL,
    source_evidence_url TEXT NOT NULL,
    last_verified_at TEXT NOT NULL,
    expires_at TEXT,
    verification_status TEXT NOT NULL CHECK (
        verification_status IN ('active', 'expired', 'unavailable', 'unverified')
    ),
    promo_code TEXT,
    campaign_name TEXT,
    suspicious_flags_json TEXT NOT NULL DEFAULT '[]',
    is_genuine_drop INTEGER NOT NULL DEFAULT 0,
    is_new_sale INTEGER NOT NULL DEFAULT 0,
    is_significant_drop INTEGER NOT NULL DEFAULT 0,
    price_drop_vs_median_pct REAL,
    historical_median_price REAL,
    historical_min_price REAL,
    radar_score REAL NOT NULL DEFAULT 0.0,
    verification_note TEXT NOT NULL DEFAULT '',
    FOREIGN KEY (brand_id) REFERENCES brands (brand_id) ON DELETE CASCADE,
    FOREIGN KEY (product_id) REFERENCES products (product_id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS price_observations (
    observation_id INTEGER PRIMARY KEY AUTOINCREMENT,
    product_id TEXT NOT NULL,
    brand_id TEXT NOT NULL,
    observed_price REAL NOT NULL,
    original_price REAL,
    currency TEXT NOT NULL DEFAULT 'INR',
    source_url TEXT NOT NULL,
    observed_at TEXT NOT NULL,
    in_stock INTEGER NOT NULL DEFAULT 1,
    notes TEXT NOT NULL DEFAULT '',
    FOREIGN KEY (brand_id) REFERENCES brands (brand_id) ON DELETE CASCADE,
    FOREIGN KEY (product_id) REFERENCES products (product_id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_obs_product_time
    ON price_observations (product_id, observed_at DESC);

CREATE INDEX IF NOT EXISTS idx_offers_status_score
    ON offers (verification_status, radar_score DESC);

CREATE TABLE IF NOT EXISTS scan_runs (
    scan_id TEXT PRIMARY KEY,
    started_at TEXT NOT NULL,
    finished_at TEXT,
    status TEXT NOT NULL CHECK (status IN ('running', 'completed', 'failed')),
    mode TEXT NOT NULL,
    products_checked INTEGER NOT NULL DEFAULT 0,
    active_offers_found INTEGER NOT NULL DEFAULT 0,
    flagged_offers_count INTEGER NOT NULL DEFAULT 0,
    errors_count INTEGER NOT NULL DEFAULT 0,
    summary TEXT NOT NULL DEFAULT ''
);

CREATE TABLE IF NOT EXISTS fetch_cache (
    url TEXT PRIMARY KEY,
    etag TEXT,
    last_modified TEXT,
    status_code INTEGER NOT NULL,
    body_text TEXT NOT NULL,
    fetched_at TEXT NOT NULL
);
