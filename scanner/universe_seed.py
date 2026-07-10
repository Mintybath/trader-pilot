"""
scanner/universe_seed.py

The scanner's default starting universe: NIFTY 50 in full, extended with a
liquid, well-known subset of NIFTY Next 50, NIFTY Midcap 100, major NSE
ETFs, and actively-traded F&O names. ~180 symbols.

This is a maintained, curated snapshot -- the same honest limitation
config.WATCHLIST already states for its own (much smaller) list, just at
scanner scale: Yahoo's free tier has no live "index constituents" feed, so
there is no way to auto-refresh this from a real-time source without a paid
API. Index membership drifts slowly (typically reviewed twice a year), so a
periodically-reviewed static list is a reasonable, honest choice.

This is only ever used ONCE, to seed the "Scanner Universe" watchlist on
first run (userdata/store.py's ensure_schema). After that, it's a normal
watchlist -- fully user-editable (add/remove any symbol, including ones not
in this list) via the exact same functions every other watchlist uses. A
stale or delisted symbol here isn't a correctness problem: scanner/engine.py
scans it like any other candidate and simply reports a per-ticker fetch
error if it no longer resolves, the same graceful-skip behavior
data/fetch.fetch_watchlist has always had.
"""

# NIFTY 50 -- complete.
NIFTY_50 = [
    "RELIANCE.NS", "TCS.NS", "HDFCBANK.NS", "ICICIBANK.NS", "INFY.NS",
    "HINDUNILVR.NS", "ITC.NS", "SBIN.NS", "BHARTIARTL.NS", "KOTAKBANK.NS",
    "LT.NS", "AXISBANK.NS", "BAJFINANCE.NS", "ASIANPAINT.NS", "MARUTI.NS",
    "HCLTECH.NS", "SUNPHARMA.NS", "TITAN.NS", "ULTRACEMCO.NS", "WIPRO.NS",
    "NESTLEIND.NS", "ADANIENT.NS", "ONGC.NS", "NTPC.NS", "POWERGRID.NS",
    "M&M.NS", "TATAMOTORS.NS", "TATASTEEL.NS", "JSWSTEEL.NS", "BAJAJFINSV.NS",
    "TECHM.NS", "INDUSINDBK.NS", "HDFCLIFE.NS", "SBILIFE.NS", "GRASIM.NS",
    "DRREDDY.NS", "CIPLA.NS", "EICHERMOT.NS", "BRITANNIA.NS", "DIVISLAB.NS",
    "HEROMOTOCO.NS", "BPCL.NS", "COALINDIA.NS", "APOLLOHOSP.NS", "ADANIPORTS.NS",
    "TATACONSUM.NS", "UPL.NS", "BAJAJ-AUTO.NS", "HINDALCO.NS", "LTIM.NS",
]

# NIFTY Next 50 -- liquid, well-known subset.
NIFTY_NEXT_50_SUBSET = [
    "ADANIGREEN.NS", "ADANIPOWER.NS", "AMBUJACEM.NS", "DLF.NS", "DABUR.NS",
    "GODREJCP.NS", "HAVELLS.NS", "ICICIPRULI.NS", "ICICIGI.NS", "IOC.NS",
    "INDIGO.NS", "IRFC.NS", "JIOFIN.NS", "LODHA.NS", "NAUKRI.NS",
    "PIDILITIND.NS", "PFC.NS", "RECLTD.NS", "SIEMENS.NS", "TVSMOTOR.NS",
    "VEDL.NS", "ZOMATO.NS", "TRENT.NS", "BEL.NS", "CANBK.NS",
    "CHOLAFIN.NS", "GAIL.NS", "HAL.NS", "INDHOTEL.NS", "INDUSTOWER.NS",
    "LICI.NS", "MOTHERSON.NS", "PNB.NS", "SAIL.NS", "SRF.NS",
    "TIINDIA.NS", "UNITDSPR.NS", "VBL.NS", "ABB.NS", "BANKBARODA.NS",
]

# NIFTY Midcap 100 -- liquid, well-known subset.
NIFTY_MIDCAP_100_SUBSET = [
    "PERSISTENT.NS", "COFORGE.NS", "MPHASIS.NS", "LTTS.NS", "POLYCAB.NS",
    "ASTRAL.NS", "AUBANK.NS", "BALKRISIND.NS", "BHARATFORG.NS", "BHEL.NS",
    "CUMMINSIND.NS", "DEEPAKNTR.NS", "DIXON.NS", "ESCORTS.NS", "EXIDEIND.NS",
    "FEDERALBNK.NS", "GMRINFRA.NS", "GODREJPROP.NS", "IDFCFIRSTB.NS", "IEX.NS",
    "IGL.NS", "INDIAMART.NS", "IPCALAB.NS", "JINDALSTEL.NS", "JUBLFOOD.NS",
    "JSWENERGY.NS", "KPITTECH.NS", "LALPATHLAB.NS", "LUPIN.NS", "MANAPPURAM.NS",
    "MAXHEALTH.NS", "MFSL.NS", "MRF.NS", "MUTHOOTFIN.NS", "NATIONALUM.NS",
    "NAVINFLUOR.NS", "NMDC.NS", "OBEROIRLTY.NS", "OFSS.NS", "OIL.NS",
    "PAGEIND.NS", "PIIND.NS", "PRESTIGE.NS", "RAMCOCEM.NS", "SCHAEFFLER.NS",
    "SONACOMS.NS", "SUNTV.NS", "SUPREMEIND.NS", "SYNGENE.NS", "TATACOMM.NS",
    "TATAELXSI.NS", "THERMAX.NS", "TORNTPHARM.NS", "TORNTPOWER.NS", "UBL.NS",
    "VOLTAS.NS", "WHIRLPOOL.NS", "ZYDUSLIFE.NS", "ABCAPITAL.NS", "ACC.NS",
    "APLAPOLLO.NS", "AARTIIND.NS",
]

# Major NSE-listed ETFs (asset_type == "etf" via market_data's provider).
MAJOR_ETFS = [
    "NIFTYBEES.NS", "BANKBEES.NS", "JUNIORBEES.NS", "GOLDBEES.NS", "LIQUIDBEES.NS",
    "ITBEES.NS", "PSUBNKBEES.NS", "SILVERBEES.NS", "CPSEETF.NS", "MON100.NS",
    "MOM50.NS", "MID150BEES.NS",
]

DEFAULT_SCAN_UNIVERSE = sorted(set(NIFTY_50 + NIFTY_NEXT_50_SUBSET + NIFTY_MIDCAP_100_SUBSET + MAJOR_ETFS))
