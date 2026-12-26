CREATE TABLE IF NOT EXISTS mola_agent_links (
    agent UUID PRIMARY KEY,
    owner UUID REFERENCES users(id),
    session_id UUID REFERENCES sessions(id) ON DELETE SET NULL,
    challenge TEXT UNIQUE,
    expires BIGINT NOT NULL,
    CHECK (session_id IS NULL OR owner IS NOT NULL)
);
