CREATE TABLE IF NOT EXISTS sentinelai_reviews (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    organization text NOT NULL,
    incident text NOT NULL,
    label text NOT NULL CHECK (label IN ('TruePositive','BenignPositive','FalsePositive')),
    analyst text NOT NULL CHECK (length(analyst) BETWEEN 1 AND 80),
    note text NOT NULL CHECK (length(note) <= 1000),
    status text NOT NULL CHECK (status IN ('In review','Reviewed','Escalated')),
    model_version text NOT NULL,
    features jsonb NOT NULL,
    reviewed_at timestamptz NOT NULL DEFAULT CURRENT_TIMESTAMP
);
