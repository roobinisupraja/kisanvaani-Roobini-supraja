-- Dataset schema. The importing and serving roles should be distinct.

CREATE TABLE IF NOT EXISTS staff (
    staff_id text NOT NULL,
    name text NOT NULL,
    role text NOT NULL,
    state text NOT NULL,
    district text,
    villages text[],
    domains text[],
    languages text[] NOT NULL,
    PRIMARY KEY (staff_id),
    CHECK (role IN ('field_officer','expert','admin')),
    CHECK ((role <> 'field_officer' OR district IS NOT NULL)),
    CHECK (languages <@ ARRAY['hi','mr','te','ta','en'])
);

CREATE TABLE IF NOT EXISTS farmers (
    farmer_id text NOT NULL,
    name text NOT NULL,
    phone text NOT NULL,
    state text NOT NULL,
    district text NOT NULL,
    village text NOT NULL,
    preferred_language text NOT NULL,
    land_acres numeric NOT NULL,
    category text NOT NULL,
    crops text[] NOT NULL,
    field_officer_id text NOT NULL,
    member_since date NOT NULL,
    PRIMARY KEY (farmer_id),
    FOREIGN KEY (field_officer_id) REFERENCES staff(staff_id),
    CHECK (preferred_language IN ('hi','mr','te','ta','en')),
    CHECK (land_acres >= 0)
);

CREATE TABLE IF NOT EXISTS mandi_prices (
    date date NOT NULL,
    state text NOT NULL,
    district text NOT NULL,
    mandi text NOT NULL,
    commodity text NOT NULL,
    variety text NOT NULL,
    unit text NOT NULL,
    min_price numeric NOT NULL,
    max_price numeric NOT NULL,
    modal_price numeric NOT NULL,
    arrivals_tonnes numeric NOT NULL,
    source text NOT NULL,
    PRIMARY KEY (date, mandi, commodity, variety),
    CHECK (unit = 'Rs/quintal'),
    CHECK (min_price >= 0 AND min_price <= modal_price AND modal_price <= max_price),
    CHECK (arrivals_tonnes >= 0)
);

CREATE TABLE IF NOT EXISTS msp_procurement (
    commodity text NOT NULL,
    season text NOT NULL,
    msp_rs_per_quintal numeric NOT NULL,
    coop_procurement_rate_rs_per_quintal numeric,
    coop_procures boolean NOT NULL,
    note text NOT NULL,
    PRIMARY KEY (commodity, season)
);

CREATE TABLE IF NOT EXISTS depots (
    depot_id text NOT NULL,
    name text NOT NULL,
    state text NOT NULL,
    district text NOT NULL,
    villages_served text[] NOT NULL,
    phone text NOT NULL,
    open_hours text NOT NULL,
    PRIMARY KEY (depot_id)
);

CREATE TABLE IF NOT EXISTS depot_inventory (
    depot_id text NOT NULL,
    item_id text NOT NULL,
    item_name text NOT NULL,
    unit text NOT NULL,
    qty_available numeric NOT NULL,
    price_rs_per_unit numeric NOT NULL,
    next_restock_date date,
    last_updated timestamptz NOT NULL,
    PRIMARY KEY (depot_id, item_id),
    FOREIGN KEY (depot_id) REFERENCES depots(depot_id),
    CHECK (qty_available >= 0),
    CHECK (price_rs_per_unit >= 0)
);

CREATE TABLE IF NOT EXISTS orders (
    order_id text NOT NULL,
    farmer_id text NOT NULL,
    depot_id text NOT NULL,
    item_id text NOT NULL,
    item_name text NOT NULL,
    qty numeric NOT NULL,
    unit text NOT NULL,
    amount_rs numeric NOT NULL,
    payment_mode text NOT NULL,
    status text NOT NULL,
    ordered_on date NOT NULL,
    expected_delivery date NOT NULL,
    delivered_on date,
    delay_reason text,
    PRIMARY KEY (order_id),
    FOREIGN KEY (farmer_id) REFERENCES farmers(farmer_id),
    FOREIGN KEY (depot_id) REFERENCES depots(depot_id)
);

CREATE TABLE IF NOT EXISTS cold_storage (
    facility_id text NOT NULL,
    name text NOT NULL,
    state text NOT NULL,
    district text NOT NULL,
    location text NOT NULL,
    capacity_quintal numeric NOT NULL,
    free_quintal numeric NOT NULL,
    rate_rs_per_quintal_per_month numeric NOT NULL,
    suitable_for text[] NOT NULL,
    min_booking_quintal numeric NOT NULL,
    last_updated timestamptz NOT NULL,
    PRIMARY KEY (facility_id),
    CHECK (free_quintal BETWEEN 0 AND capacity_quintal)
);

CREATE TABLE IF NOT EXISTS storage_bookings (
    booking_id text NOT NULL,
    farmer_id text NOT NULL,
    facility_id text NOT NULL,
    commodity text NOT NULL,
    quantity_quintal numeric NOT NULL,
    from_date date NOT NULL,
    to_date date NOT NULL,
    status text NOT NULL,
    amount_due_rs numeric NOT NULL,
    PRIMARY KEY (booking_id),
    FOREIGN KEY (farmer_id) REFERENCES farmers(farmer_id),
    FOREIGN KEY (facility_id) REFERENCES cold_storage(facility_id),
    CHECK (from_date <= to_date)
);

CREATE TABLE IF NOT EXISTS loans (
    loan_id text NOT NULL,
    farmer_id text NOT NULL,
    type text NOT NULL,
    sanctioned_limit_rs numeric NOT NULL,
    outstanding_rs numeric NOT NULL,
    interest_rate_pct numeric NOT NULL,
    prompt_repayment_rate_pct numeric NOT NULL,
    next_due_date date NOT NULL,
    next_due_amount_rs numeric NOT NULL,
    status text NOT NULL,
    days_overdue integer NOT NULL,
    lender text NOT NULL,
    PRIMARY KEY (loan_id),
    FOREIGN KEY (farmer_id) REFERENCES farmers(farmer_id)
);

CREATE TABLE IF NOT EXISTS ledger (
    txn_id text NOT NULL,
    farmer_id text NOT NULL,
    date date NOT NULL,
    type text NOT NULL,
    amount_rs numeric NOT NULL,
    description text NOT NULL,
    reference text,
    member_account_balance_rs numeric NOT NULL,
    PRIMARY KEY (txn_id),
    FOREIGN KEY (farmer_id) REFERENCES farmers(farmer_id)
);

CREATE TABLE IF NOT EXISTS insurance_claims (
    claim_id text NOT NULL,
    farmer_id text NOT NULL,
    scheme text NOT NULL,
    crop text NOT NULL,
    season text NOT NULL,
    sum_insured_rs numeric NOT NULL,
    loss_reported_on date NOT NULL,
    cause text NOT NULL,
    status text NOT NULL,
    assessed_loss_pct numeric,
    approved_amount_rs numeric,
    paid_on date,
    rejection_reason text,
    PRIMARY KEY (claim_id),
    FOREIGN KEY (farmer_id) REFERENCES farmers(farmer_id),
    CHECK (assessed_loss_pct BETWEEN 0 AND 100)
);

CREATE TABLE IF NOT EXISTS schemes (
    scheme_id text NOT NULL,
    name text NOT NULL,
    domain text NOT NULL,
    current_document text NOT NULL,
    superseded_documents text[],
    states text[] NOT NULL,
    PRIMARY KEY (scheme_id)
);

CREATE TABLE IF NOT EXISTS subsidy_applications (
    application_id text NOT NULL,
    farmer_id text NOT NULL,
    scheme_id text NOT NULL,
    applied_on date NOT NULL,
    area_acres numeric NOT NULL,
    status text NOT NULL,
    subsidy_rs numeric,
    paid_on date,
    note text NOT NULL,
    PRIMARY KEY (application_id),
    FOREIGN KEY (farmer_id) REFERENCES farmers(farmer_id),
    FOREIGN KEY (scheme_id) REFERENCES schemes(scheme_id)
);

CREATE TABLE IF NOT EXISTS chemicals (
    chemical text NOT NULL,
    type text NOT NULL,
    status text NOT NULL,
    aliases text[] NOT NULL,
    notes text,
    dataset_note text NOT NULL,
    PRIMARY KEY (chemical),
    CHECK (status IN ('approved','restricted','banned'))
);

CREATE TABLE IF NOT EXISTS dose_limits (
    chemical text NOT NULL,
    crop text NOT NULL,
    target text NOT NULL,
    max_dose_per_acre numeric NOT NULL,
    dose_unit text NOT NULL,
    water_litres_per_acre numeric NOT NULL,
    pre_harvest_interval_days integer NOT NULL,
    max_sprays_per_season integer NOT NULL,
    do_not_spray_if_rain_within_hours integer NOT NULL,
    dataset_note text NOT NULL,
    PRIMARY KEY (chemical, crop, target),
    FOREIGN KEY (chemical) REFERENCES chemicals(chemical),
    CHECK (max_dose_per_acre > 0 AND water_litres_per_acre > 0),
    CHECK (pre_harvest_interval_days >= 0 AND max_sprays_per_season > 0 AND do_not_spray_if_rain_within_hours >= 0)
);

CREATE TABLE IF NOT EXISTS glossary (
    term text NOT NULL,
    language text NOT NULL,
    romanised text NOT NULL,
    english text NOT NULL,
    category text NOT NULL,
    PRIMARY KEY (term, language, romanised, english, category),
    CHECK (language IN ('hi','mr','te','ta','en'))
);

CREATE INDEX IF NOT EXISTS farmers_district_idx ON farmers (district);
CREATE INDEX IF NOT EXISTS mandi_market_idx ON mandi_prices (mandi, commodity, date DESC);
CREATE INDEX IF NOT EXISTS orders_farmer_idx ON orders (farmer_id);
CREATE INDEX IF NOT EXISTS loans_farmer_idx ON loans (farmer_id);
CREATE INDEX IF NOT EXISTS ledger_farmer_idx ON ledger (farmer_id);
CREATE INDEX IF NOT EXISTS insurance_claims_farmer_idx ON insurance_claims (farmer_id);
CREATE INDEX IF NOT EXISTS subsidy_applications_farmer_idx ON subsidy_applications (farmer_id);
CREATE INDEX IF NOT EXISTS storage_bookings_farmer_idx ON storage_bookings (farmer_id);

-- Serving code must set transaction-local identity only after token verification.
-- The owner runs ingestion. The runtime role must never own these tables or have BYPASSRLS.
ALTER TABLE farmers ENABLE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS permit_scoped_read ON farmers;
CREATE POLICY permit_scoped_read ON farmers FOR SELECT USING (
    (current_setting('kisanvaani.role', true) = 'farmer'
        AND farmer_id = current_setting('kisanvaani.subject', true))
    OR (current_setting('kisanvaani.role', true) = 'field_officer'
        AND district = current_setting('kisanvaani.district', true))
);

ALTER TABLE orders ENABLE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS permit_scoped_read ON orders;
CREATE POLICY permit_scoped_read ON orders FOR SELECT USING (
    (current_setting('kisanvaani.role', true) = 'farmer'
        AND farmer_id = current_setting('kisanvaani.subject', true))
    OR (current_setting('kisanvaani.role', true) = 'field_officer'
        AND EXISTS (SELECT 1 FROM farmers WHERE farmers.farmer_id = orders.farmer_id))
);

ALTER TABLE loans ENABLE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS permit_scoped_read ON loans;
CREATE POLICY permit_scoped_read ON loans FOR SELECT USING (
    (current_setting('kisanvaani.role', true) = 'farmer'
        AND farmer_id = current_setting('kisanvaani.subject', true))
    OR (current_setting('kisanvaani.role', true) = 'field_officer'
        AND EXISTS (SELECT 1 FROM farmers WHERE farmers.farmer_id = loans.farmer_id))
);

ALTER TABLE ledger ENABLE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS permit_scoped_read ON ledger;
CREATE POLICY permit_scoped_read ON ledger FOR SELECT USING (
    (current_setting('kisanvaani.role', true) = 'farmer'
        AND farmer_id = current_setting('kisanvaani.subject', true))
    OR (current_setting('kisanvaani.role', true) = 'field_officer'
        AND EXISTS (SELECT 1 FROM farmers WHERE farmers.farmer_id = ledger.farmer_id))
);

ALTER TABLE insurance_claims ENABLE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS permit_scoped_read ON insurance_claims;
CREATE POLICY permit_scoped_read ON insurance_claims FOR SELECT USING (
    (current_setting('kisanvaani.role', true) = 'farmer'
        AND farmer_id = current_setting('kisanvaani.subject', true))
    OR (current_setting('kisanvaani.role', true) = 'field_officer'
        AND EXISTS (SELECT 1 FROM farmers WHERE farmers.farmer_id = insurance_claims.farmer_id))
);

ALTER TABLE subsidy_applications ENABLE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS permit_scoped_read ON subsidy_applications;
CREATE POLICY permit_scoped_read ON subsidy_applications FOR SELECT USING (
    (current_setting('kisanvaani.role', true) = 'farmer'
        AND farmer_id = current_setting('kisanvaani.subject', true))
    OR (current_setting('kisanvaani.role', true) = 'field_officer'
        AND EXISTS (SELECT 1 FROM farmers WHERE farmers.farmer_id = subsidy_applications.farmer_id))
);

ALTER TABLE storage_bookings ENABLE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS permit_scoped_read ON storage_bookings;
CREATE POLICY permit_scoped_read ON storage_bookings FOR SELECT USING (
    (current_setting('kisanvaani.role', true) = 'farmer'
        AND farmer_id = current_setting('kisanvaani.subject', true))
    OR (current_setting('kisanvaani.role', true) = 'field_officer'
        AND EXISTS (SELECT 1 FROM farmers WHERE farmers.farmer_id = storage_bookings.farmer_id))
);
