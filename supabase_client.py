"""
supabase_client.py

Singleton Supabase client shared by journal/store.py, userdata/store.py, the
FastAPI server (server/deps.py), and the CLI (cli.py). Always uses the
service_role key -- this process is the trusted backend and the schema's
Row Level Security is fully locked down for every other role (see
supabase/migrations/0001_init.sql), so service_role's RLS bypass is what
lets any of this code read or write at all.
"""

from functools import lru_cache

from supabase import Client, create_client

import config


@lru_cache(maxsize=1)
def get_client() -> Client:
    if not config.SUPABASE_URL or not config.SUPABASE_SERVICE_ROLE_KEY:
        raise RuntimeError(
            "SUPABASE_URL and SUPABASE_SERVICE_ROLE_KEY must be set in the environment. "
            "Run supabase/migrations/0001_init.sql in the Supabase SQL Editor first, then "
            "set both variables before starting the server or CLI."
        )
    return create_client(config.SUPABASE_URL, config.SUPABASE_SERVICE_ROLE_KEY)
