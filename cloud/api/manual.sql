CREATE TABLE manual_transactions(
    id UUID PRIMARY KEY,
    owner UUID NOT NULL REFERENCES users,
    actor UUID NOT NULL REFERENCES users,
    reference TEXT NOT NULL UNIQUE,
    amount_mmk BIGINT NOT NULL CHECK(amount_mmk>=0),
    delta INTEGER NOT NULL CHECK(delta<>0),
    created BIGINT NOT NULL,
    CHECK(owner<>actor)
);
