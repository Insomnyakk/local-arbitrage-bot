CREATE TABLE IF NOT EXISTS roi_config (
    scope TEXT PRIMARY KEY,          -- 'default' or category name
    min_roi_pct REAL DEFAULT 0.30,   -- 0.30 = 30% minimum ROI
    min_profit REAL DEFAULT 35.0,    -- $35 minimum dollar profit
    match_mode TEXT DEFAULT 'both',  -- 'both' or 'either'
    min_ask_ratio REAL DEFAULT 0.40, -- skip if Max Buy < 40% of asking
    updated_at TEXT DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS listings (
    id TEXT PRIMARY KEY,
    source TEXT NOT NULL,            -- 'craigslist', 'offerup', etc.
    title TEXT NOT NULL,
    url TEXT NOT NULL,
    asking_price REAL,
    category TEXT,
    urgency_score INTEGER DEFAULT 0,
    wave1_offer REAL,
    wave2_offer REAL,
    created_at TEXT DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS wave_claims (
    listing_id TEXT NOT NULL,
    wave INTEGER NOT NULL,           -- 1 (Anchor) or 2 (Closer)
    user_id TEXT NOT NULL,
    username TEXT NOT NULL,
    claimed_at TEXT DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (listing_id, wave)
);

-- Default + Category ROI Presets
INSERT OR IGNORE INTO roi_config (scope, min_roi_pct, min_profit, match_mode, min_ask_ratio) VALUES
  ('default',        0.30, 35.0, 'both', 0.40),
  ('gaming',         0.25, 25.0, 'both', 0.40),
  ('computers',      0.25, 35.0, 'both', 0.40),
  ('synthesizers',   0.30, 50.0, 'both', 0.40),
  ('audio',          0.40, 60.0, 'both', 0.40),
  ('cameras',        0.35, 40.0, 'both', 0.40),
  ('antiques_tools', 0.45, 75.0, 'both', 0.40),
  ('historical',     0.45, 50.0, 'both', 0.40);
