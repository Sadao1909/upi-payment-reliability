CREATE TABLE merchants (
    merchant_id integer PRIMARY KEY,
    city text NOT NULL,
    category text NOT NULL,
    size_tier text NOT NULL CHECK (size_tier IN ('Small', 'Medium', 'Large')),
    UNIQUE (merchant_id, city)
);

CREATE TABLE transactions (
    transaction_id integer PRIMARY KEY,
    payment_ref integer NOT NULL,
    merchant_id integer NOT NULL,
    bank_name text NOT NULL,
    amount_paise bigint NOT NULL CHECK (amount_paise > 0),
    failure_reason text NOT NULL,
    attempt_no integer NOT NULL CHECK (attempt_no BETWEEN 1 AND 2),
    created_at timestamp NOT NULL,
    payment_status text NOT NULL CHECK (payment_status IN ('SUCCESS', 'FAILED')),
    city text NOT NULL,
    failure_class text NOT NULL CHECK (failure_class IN ('Approved', 'Business', 'Technical')),
    elapsed integer NOT NULL CHECK (elapsed >= 0 AND elapsed < 7776000),
    date_key integer NOT NULL,
    hour integer NOT NULL CHECK (hour BETWEEN 0 AND 23),
    week integer NOT NULL CHECK (week BETWEEN 0 AND 12),
    route_eligible integer NOT NULL CHECK (route_eligible IN (0, 1)),
    UNIQUE (payment_ref, attempt_no),
    FOREIGN KEY (merchant_id, city) REFERENCES merchants (merchant_id, city),
    CHECK ((payment_status = 'SUCCESS') = (failure_reason = 'approved')),
    CHECK ((payment_status = 'SUCCESS') = (failure_class = 'Approved')),
    CHECK ((route_eligible = 1) = (failure_reason IN ('bank_server_down', 'route_timeout')))
);

CREATE TABLE npci_benchmark (
    bank text PRIMARY KEY,
    volume_million numeric NOT NULL CHECK (volume_million > 0),
    approval_pct numeric NOT NULL CHECK (approval_pct BETWEEN 0 AND 100),
    business_pct numeric NOT NULL CHECK (business_pct BETWEEN 0 AND 100),
    technical_pct numeric NOT NULL CHECK (technical_pct BETWEEN 0 AND 100)
);
