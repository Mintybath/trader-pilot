-- 0001_init.sql
--
-- Initial schema for TraderPilot AI's Supabase backend. Run this once in
-- the Supabase SQL Editor (Dashboard -> SQL Editor -> New query -> paste
-- -> Run) before starting the server. PostgREST (the API the Python
-- `supabase` client talks to) cannot run DDL itself, so table creation is
-- a manual, one-time step -- there is no migration runner in this project.
--
-- Mirrors the old storage/journal.db SQLite schema (journal/store.py +
-- userdata/store.py), collapsed to its final shape: the old flat
-- `watchlist` table and its one-time migration into `watchlists` /
-- `watchlist_items` don't apply to a fresh database, so only the
-- multi-watchlist tables are created here.
--
-- RLS is enabled on every table with NO policies attached, i.e. fully
-- locked down for the `anon` and `authenticated` roles. Only the backend
-- (which holds the service_role key) can read or write -- service_role
-- bypasses RLS entirely, so this is defense-in-depth in case the anon key
-- is ever used against this project directly, not something the app needs
-- policies for.

-- --- paper-trade journal -----------------------------------------------

create table if not exists signals (
    id bigint generated always as identity primary key,
    timestamp text not null,              -- candle timestamp the signal fired on (ISO 8601)
    ticker text not null,
    signal_type text not null,            -- 'BUY' or 'SELL'
    entry_price double precision not null,
    stop_price double precision not null,          -- LIVE stop, may move to breakeven
    original_stop_price double precision not null, -- fixed at entry, used to compute R
    target_price double precision not null,        -- never trails
    rule_fired text not null,             -- comma-separated condition names that fired
    explanation text not null,
    status text not null default 'OPEN',  -- 'OPEN', 'HIT_TARGET', or 'HIT_STOP'
    outcome_timestamp text,
    outcome_price double precision,
    trend_at_entry text
);

create table if not exists trade_events (
    id bigint generated always as identity primary key,
    trade_id bigint not null references signals(id),
    event_type text not null,             -- 'MOVE_STOP_TO_BREAKEVEN' or 'SCALE_OUT'
    timestamp text not null,
    price double precision not null,
    position_pct double precision,        -- SCALE_OUT: % of position closed; NULL otherwise
    explanation text not null
);

create table if not exists trade_notes (
    id bigint generated always as identity primary key,
    trade_id bigint not null references signals(id),
    created_at text not null,
    note text not null default '',
    mistake_tags text not null default '',  -- comma-separated, from userdata.store.MISTAKE_TAGS
    emotion text,
    followed_plan boolean,
    rating integer                          -- 1-5 self review
);

-- --- watchlists -----------------------------------------------------------

create table if not exists watchlists (
    id bigint generated always as identity primary key,
    name text not null unique,
    created_at text not null,
    sort_order integer not null default 0
);

create table if not exists watchlist_items (
    id bigint generated always as identity primary key,
    watchlist_id bigint not null references watchlists(id),
    ticker text not null,
    added_at text not null,
    sort_order integer not null default 0,
    pinned boolean not null default false,
    note text,
    unique (watchlist_id, ticker)
);

-- --- settings, analysis audit trail, recency -------------------------------

create table if not exists settings (
    key text primary key,
    value text not null,
    updated_at text not null
);

create table if not exists analysis_snapshots (
    id bigint generated always as identity primary key,
    ticker text not null,
    interval text not null,
    candle_ts text not null,
    created_at text not null,
    verdict text not null,
    confidence double precision not null,
    payload text not null,                -- JSON, serialized in Python before insert
    unique (ticker, interval, candle_ts)
);

create table if not exists recently_viewed (
    ticker text primary key,
    last_viewed_at text not null
);

-- get_last_analyzed() (userdata/store.py) needs "MAX(candle_ts) per ticker",
-- a GROUP BY the PostgREST client can't express directly -- a plain view
-- makes it queryable like any other table via .table('last_analyzed_view').
create or replace view last_analyzed_view as
    select ticker, max(candle_ts) as last_ts
    from analysis_snapshots
    group by ticker;

-- --- lock everything down for anon/authenticated; service_role bypasses RLS ---

alter table signals enable row level security;
alter table trade_events enable row level security;
alter table trade_notes enable row level security;
alter table watchlists enable row level security;
alter table watchlist_items enable row level security;
alter table settings enable row level security;
alter table analysis_snapshots enable row level security;
alter table recently_viewed enable row level security;
