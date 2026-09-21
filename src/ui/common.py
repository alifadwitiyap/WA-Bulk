"""Streamlit UI navigation & shared styling (E4.T4).

Modern sidebar + header, branding, health indicators, custom CSS.
"""
from __future__ import annotations

import streamlit as st

# Page keys must match app.py routing; values are display labels with icons
# Setup sengaja paling bawah (user request) — default page adalah Upload & Create Job
PAGE_DEFS: list[tuple[str, str, str]] = [
    ("Upload & Create Job", "📤", "Upload & Create Job"),
    ("Jobs", "📋", "Jobs"),
    ("Job Detail", "👁", "Job Detail"),
    ("Scheduler / Queue", "⚙️", "Scheduler / Queue"),
    ("Settings", "🛠️", "Settings"),
    ("Logs / Audit", "📜", "Logs / Audit"),
    ("Setup", "🧭", "Setup"),
]

ICON_MAP = {key: icon for key, icon, _ in PAGE_DEFS}
LABEL_MAP = {key: label for key, _, label in PAGE_DEFS}


def _inject_css() -> None:
    """Inject global CSS for modern look. Called every rerun.

    Streamlit nuked the DOM (including injected <style>) on every widget
    interaction / page click. The old guard caused custom CSS to vanish
    after the first click, reverting sidebar nav to raw radio buttons.
    Re-injecting every run is safe: identical <style> blocks don't
    accumulate visually, and the browser deduplicates them in the cascade.
    """
    st.markdown(
        """
<style>
/* ponytail: Inter font is fetched by the browser on first paint only when
   the CSS @import resolves; dropping the remote @import removes a
   render-blocking network round-trip from every Streamlit rerun (the style
   block is re-injected on each interaction). The stack below degrades to the
   native OS UI font (Segoe UI / SF / Roboto) which is metrically similar.
   Re-add a self-hosted woff2 under static/ if pixel-exact Inter is needed. */
:root {
    --wa-primary: #0F172A;
    --wa-on-primary: #F1F5F9;
    --wa-secondary: #1E293B;
    --wa-accent: #047857;
    --wa-on-accent: #FFFFFF;
    --wa-bg: #0F172A;
    --wa-fg: #F1F5F9;
    --wa-card: #1E293B;
    --wa-muted: #1E293B;
    --wa-muted-fg: #94A3B8;
    --wa-border: #334155;
    --wa-destructive: #EF4444;
    --wa-ring: #047857;
}

/* ── Base Typography ── */
html, body, [data-testid="stAppViewContainer"], [class*="stApp"] {
    font-family: 'Inter', -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif !important;
    -webkit-font-smoothing: antialiased;
    -moz-osx-font-smoothing: grayscale;
    background: var(--wa-bg);
    color: var(--wa-fg);
    font-size: 16px;
    line-height: 1.5;
}
h1, h2, h3, h4, h5, h6 {
    font-family: 'Inter', sans-serif !important;
    color: var(--wa-fg) !important;
    font-weight: 700;
    letter-spacing: -0.01em;
}
/* Scope Inter to user-content only; never touch Streamlit internal icons */
[data-testid="stAppViewContainer"] p,
[data-testid="stAppViewContainer"] > .block-container label,
[data-testid="stAppViewContainer"] > .block-container li,
[data-testid="stAppViewContainer"] > .block-container td,
[data-testid="stAppViewContainer"] > .block-container th,
.stMarkdown p, .stMarkdown span, .stMarkdown li,
.stCaption, .stText, [data-testid="stMetricValue"],
[data-testid="stAlert"] p, [data-testid="stAlert"] span {
    font-family: 'Inter', -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif !important;
}
/* Protect Material Symbols / Icons from any font override */
span[class*="material-symbols"],
span[class*="MaterialSymbols"],
[data-testid*="icon"] span,
.stIcon span,
svg {
    font-family: 'Material Symbols Outlined', 'Material Icons' !important;
    font-variation-settings: normal !important;
}

/* ── Sidebar (Swiss Dark Panel) ── */
[data-testid="stSidebar"] {
    background: var(--wa-primary);
    border-right: 1px solid rgba(255,255,255,0.06);
    overflow-y: auto;
    overflow-x: hidden;
}
[data-testid="stSidebar"] * {
    color: #CBD5E1;
}
[data-testid="stSidebar"] h1, [data-testid="stSidebar"] h2, [data-testid="stSidebar"] h3 {
    color: #F1F5F9 !important;
}

/* Radio nav - pill style */
[data-testid="stSidebar"] div[role="radiogroup"] > label,
[data-testid="stSidebar"] div[role="radiogroup"] > div {
    display: flex !important;
    align-items: center !important;
    width: 100% !important;
    background: rgba(255,255,255,0.04);
    border: 1px solid rgba(255,255,255,0.06);
    border-radius: 8px;
    padding: 10px 14px !important;
    margin-bottom: 4px;
    min-height: 44px;
    transition: background-color 0.2s ease, border-color 0.2s ease;
    color: #CBD5E1;
    font-size: 14px;
    font-weight: 500;
    box-sizing: border-box !important;
    white-space: nowrap !important;
    overflow: hidden !important;
}
[data-testid="stSidebar"] div[role="radiogroup"] > label:hover,
[data-testid="stSidebar"] div[role="radiogroup"] > div:hover {
    background: rgba(255,255,255,0.08);
}

/* Hide native radio dot — collapse its container so it doesn't push text */
[data-testid="stSidebar"] div[role="radiogroup"] > label > div:first-child,
[data-testid="stSidebar"] div[role="radiogroup"] > div > div:first-child,
[data-testid="stSidebar"] div[role="radiogroup"] input[type="radio"] {
    width: 0 !important; height: 0 !important;
    min-width: 0 !important; min-height: 0 !important;
    margin: 0 !important; padding: 0 !important;
    border: none !important; background: transparent !important;
    opacity: 0 !important; color: transparent !important;
    position: absolute !important; pointer-events: none !important;
    flex: 0 0 auto !important;
}
/* Ensure text container fills remaining width and is left-aligned */
[data-testid="stSidebar"] div[role="radiogroup"] > label > div:last-child,
[data-testid="stSidebar"] div[role="radiogroup"] > div > div:last-child {
    flex: 1 1 auto !important;
    text-align: left !important;
    padding-left: 0 !important;
    overflow: hidden !important;
    text-overflow: ellipsis !important;
    white-space: nowrap !important;
}

/* ── Sidebar Element Spacing ── */
[data-testid="stSidebar"] [data-testid="stMarkdownContainer"] {
    margin-bottom: 8px;
}
[data-testid="stSidebar"] [data-testid="stHorizontalBlock"] {
    gap: 8px !important;
}

/* ── Metric Cards (Swiss Clean) ── */
[data-testid="stMetric"] {
    background: var(--wa-card);
    border: 1px solid var(--wa-border);
    border-radius: 10px;
    padding: 12px 16px;
    box-shadow: none;
    transition: box-shadow 0.2s ease;
}
[data-testid="stMetric"]:hover {
    box-shadow: 0 2px 8px rgba(0,0,0,0.04);
}
[data-testid="stMetric"] label {
    color: var(--wa-muted-fg) !important;
    font-size: 11px !important;
    letter-spacing: 0.04em;
    text-transform: uppercase;
    font-weight: 600;
    margin-bottom: 4px !important;
}
[data-testid="stMetricValue"] {
    color: var(--wa-fg) !important;
    font-weight: 700;
    font-size: 1.25rem !important;
    line-height: 1.3 !important;
}

/* ── Buttons (Flat Swiss) ── */
.stButton > button, button[kind="secondary"] {
    border-radius: 8px;
    font-weight: 600;
    font-size: 14px;
    border: 1px solid var(--wa-border);
    padding: 10px 18px;
    min-height: 44px;
    transition: background-color 0.2s ease, border-color 0.2s ease, box-shadow 0.2s ease;
    cursor: pointer;
    background: var(--wa-card);
    color: var(--wa-fg);
    display: inline-flex !important;
    align-items: center !important;
    justify-content: center !important;
}
.stButton > button:hover {
    border-color: #CBD5E1;
    background: var(--wa-muted);
    box-shadow: none;
    transform: none;
}
.stButton > button[kind="primary"], div[data-testid="stButton"] > button[kind="primary"] {
    background: var(--wa-accent) !important;
    color: var(--wa-on-accent) !important;
    border: none !important;
    box-shadow: none;
    font-weight: 700;
}
.stButton > button[kind="primary"]:hover {
    background: #047857 !important;
    box-shadow: none;
    transform: none;
}

/* ── Dataframes ── */
[data-testid="stDataFrame"] {
    border-radius: 10px;
    overflow: hidden;
    border: 1px solid var(--wa-border);
    box-shadow: none;
}

/* ── Alerts / Info boxes ── */
[data-testid="stAlert"] {
    border-radius: 8px;
    border: 1px solid var(--wa-border);
}

/* ── Expander ── */
.streamlit-expanderHeader {
    border-radius: 8px;
    background: var(--wa-muted);
    font-weight: 600;
    font-size: 14px;
    border: 1px solid var(--wa-border);
}

/* ── Page Header ── */
.wa-header {
    display: flex; align-items: center; gap: 14px;
    padding: 12px 0 16px 0;
    border-bottom: 1px solid var(--wa-border);
    margin-bottom: 20px;
}
.wa-logo {
    width: 44px; height: 44px; border-radius: 10px;
    display: flex; align-items: center; justify-content: center;
    background: var(--wa-accent);
    color: white; font-size: 20px; font-weight: 800;
}
.wa-title { font-size: 20px; font-weight: 700; color: var(--wa-fg); line-height: 1.2; }
.wa-subtitle { font-size: 13px; color: var(--wa-muted-fg); letter-spacing: 0.01em; }
.wa-badge {
    display: inline-flex; align-items: center; gap: 6px;
    background: var(--wa-muted); color: var(--wa-fg); font-size: 11px; font-weight: 600;
    padding: 4px 10px; border-radius: 999px; border: 1px solid var(--wa-border);
}
.wa-badge-dot { width: 8px; height: 8px; border-radius: 999px; background: var(--wa-accent); }

/* ── Bordered Containers (Cards) ── */
div[data-testid="stVerticalBlock"] > div[data-testid="stElementContainer"][style*="border"] {
    border-radius: 10px !important;
    border-color: var(--wa-border) !important;
}

/* ── Input Focus Rings ── */
.stTextInput input:focus, .stTextArea textarea:focus, .stSelectbox select:focus,
.stNumberInput input:focus {
    border-color: var(--wa-ring) !important;
    box-shadow: 0 0 0 3px rgba(30, 58, 95, 0.12) !important;
}
.stTextInput > div > div > input,
.stTextInput > div > div {
    max-width: 100% !important;
}

/* ── Tabs ── */
[data-testid="stTabs"] button[role="tab"] {
    font-weight: 600;
    font-size: 14px;
    padding: 8px 16px;
    min-height: 44px;
}

/* ── Responsive ── */
@media (max-width: 768px) {
    [data-testid="stSidebar"] {
        min-width: 260px !important;
        max-width: 280px !important;
    }
    [data-testid="stSidebar"][aria-expanded="false"] {
        transform: translateX(-100%);
        margin-left: -280px;
    }
    section.main .block-container {
        padding-left: 1rem !important;
        padding-right: 1rem !important;
        max-width: 100% !important;
    }
    [data-testid="stMetricValue"] {
        font-size: 1.1rem !important;
    }
    .wa-sidebar-footer-caption {
        display: none;
    }
}

/* ── Check Cards (Setup page) ── */
.wa-check-card {
    display: flex; align-items: flex-start; gap: 12px;
    padding: 12px 14px; border-radius: 8px; margin-bottom: 8px;
    background: var(--wa-card); border: 1px solid var(--wa-border);
    border-left: 4px solid var(--wa-muted-fg);
    font-size: 13px; line-height: 1.5; color: var(--wa-fg);
}
.wa-check-card.wa-status-ok { border-left-color: var(--wa-accent); }
.wa-check-card.wa-status-err { border-left-color: var(--wa-destructive); }

/* ── Status Pills / Badges (dark-first, DESIGN.md) ── */
.wa-status-pill {
    display: inline-flex;
    align-items: center;
    gap: 6px;
    padding: 4px 12px;
    border-radius: 999px;
    font-size: 12px;
    font-weight: 700;
    line-height: 1.2;
    border: 1px solid transparent;
}
.wa-pill-success {
    background: #052E16;
    color: #86EFAC;
    border-color: #166534;
}
.wa-pill-warning {
    background: #451A03;
    color: #FCD34D;
    border-color: #78350F;
}
.wa-pill-error {
    background: #450A0A;
    color: #FCA5A5;
    border-color: #7F1D1D;
}
.wa-pill-info {
    background: #1E293B;
    color: #CBD5E1;
    border-color: #334155;
}
.wa-pill-neutral {
    background: #1E293B;
    color: #CBD5E1;
    border-color: #334155;
}

/* ── Sidebar Quick Buttons (dark-first) ── */
.wa-sidebar-btn {
    width: 100%; border-radius: 8px;
    border: 1px solid var(--wa-border);
    background: var(--wa-card); color: var(--wa-fg);
    padding: 10px 14px; cursor: pointer; font-size: 14px;
    min-height: 44px; transition: background-color 0.15s ease;
    display: flex; align-items: center; justify-content: center;
    box-sizing: border-box !important;
    white-space: nowrap !important;
    overflow: hidden !important;
}
.wa-sidebar-btn:hover { background: var(--wa-muted); }

/* ── Entrance Animation & Focus Ring ── */
/* ponytail: scoped to .wa-fade-in instead of `.stApp > div` — Streamlit
   rebuilds the DOM on every interaction, so a bare descendant selector
   replays a 0.5s fade on each click. Opt in per element instead. */
@keyframes wa-fade-in {
    from { opacity: 0; transform: translateY(10px); }
    to   { opacity: 1; transform: translateY(0); }
}
.wa-fade-in { animation: wa-fade-in 0.5s ease-out; }

:focus-visible {
    outline: 2px solid var(--wa-ring);
    outline-offset: 2px;
}

/* ── Reduced Motion ── */
@media (prefers-reduced-motion: reduce) {
    *, *::before, *::after {
        transition-duration: 0.01ms !important;
        animation-duration: 0.01ms !important;
    }
}

/* ── Shared Empty State (reusable) ── */
.wa-empty {
    text-align: center;
    padding: 22px 18px;
    background: var(--wa-card);
    border: 1px dashed var(--wa-border);
    border-radius: 10px;
    color: var(--wa-muted-fg);
    margin: 8px 0 14px 0;
}
.wa-empty-icon { font-size: 36px; line-height: 1; margin-bottom: 8px; }
.wa-empty-title { font-weight: 700; color: var(--wa-fg); font-size: 15px; margin-bottom: 4px; }
.wa-empty-hint { font-size: 13px; color: #94A3B8; }
.wa-empty-hint code, .wa-empty-action code {
    font-family: ui-monospace, 'SF Mono', Menlo, Consolas, monospace;
    font-size: 12px;
    background: rgba(255,255,255,0.06);
    border: 1px solid rgba(255,255,255,0.08);
    border-radius: 4px;
    padding: 1px 5px;
}
.wa-empty-hint b { color: #F1F5F9; font-weight: 600; }
.wa-empty-action { font-size: 12px; color: var(--wa-muted-fg); margin-top: 8px; font-style: italic; }

/* ── Shared Alert Card (danger/warning/success) ── */
.wa-alert-card {
    padding: 12px 16px;
    border-radius: 10px;
    border: 1px solid var(--wa-border);
    border-left: 4px solid var(--wa-muted-fg);
    font-size: 13px;
    line-height: 1.5;
    color: var(--wa-fg);
    margin-bottom: 8px;
}
.wa-alert-danger { background: #450A0A; border-color: #7F1D1D; border-left-color: var(--wa-destructive); color: #FCA5A5; }
.wa-alert-success { background: #052E16; border-color: #166534; border-left-color: var(--wa-accent); color: #86EFAC; }
.wa-alert-warning { background: #451A03; border-color: #78350F; border-left-color: var(--wa-warning-border, #B45309); color: #FCD34D; }

/* ── Shared Info Card (job summary, preview) ── */
.wa-info-card {
    background: var(--wa-card);
    border: 1px solid var(--wa-border);
    border-radius: 10px;
    padding: 14px 16px;
    display: flex;
    justify-content: space-between;
    align-items: center;
}

</style>
        """,
        unsafe_allow_html=True,
    )


def set_up_page() -> None:
    """Shared boilerplate — must be first Streamlit call per run."""
    # set_page_config can only be called once per run; guard against double call
    try:
        st.set_page_config(page_title="WA-Bulk", page_icon="💬", layout="wide", initial_sidebar_state="expanded")
    except Exception:
        pass
    _inject_css()
    # Settings cache: handled inside get_settings() — call it once here to
    # populate session_state so downstream code can read it cheaply.
    get_settings()
    # Guard banner — must come AFTER set_page_config but BEFORE page body
    render_guard_banner()


def get_settings():
    """Return cached settings.

    Pydantic Settings() instantiation re-parses .env + validates every call —
    the original implementation did this 5-10x per Streamlit rerun (each
    get_settings() call site + each guard_status() + each page). Cache the
    result in st.session_state so it survives reruns.

    Note: does NOT call set_up_page(). set_up_page() calls get_settings()
    to populate the cache as one of its first steps, so a get_settings()
    that bootstrapped the page would recurse forever. The cache check is
    pure dict work and safe to call from any context (including tests).
    """
    if "settings" not in st.session_state:
        from src.config.settings import load_settings as _load

        st.session_state.settings = _load()
    return st.session_state.settings


def guard_status(ttl_seconds: int = 10) -> dict:
    """Read kill_switch + working_hours from AppConfig DB.

    Returns dict with:
      - ks_on: bool
      - wh_on: bool
      - wh_start, wh_end, wh_days: str
      - within_wh: bool
      - now_local: datetime (Asia/Jakarta)
      - next_window_local: datetime (next working window start, Asia/Jakarta)
      - off_time: bool (True if worker is currently NOT allowed to send)
      - reason: str ("kill_switch" | "off_hours" | "ok")
      - _cached_at: float (time.time() of last DB read; for invalidation)

    Used by the top-of-page banner and the dashboard job-row OFF Time badge.
    Safe to call from any page; never raises.

    Performance: cached in st.session_state with a short TTL (10s default).
    The original implementation opened a fresh DB session + did 5 config reads
    on EVERY call — and both the guard banner AND the Jobs page call this
    per rerun, so 2 sessions + 10 reads per render. The cache eliminates that
    within the TTL window without making the UI feel stale.

    Hot-reload: re-reads ``app_config`` on each non-cached call so changes via
    Settings page take effect immediately (no Streamlit reboot required).
    """
    import time as _time

    out = {
        "ks_on": False,
        "wh_on": False,
        "wh_start": "00:00",
        "wh_end": "23:59",
        "wh_days": "mon,tue,wed,thu,fri,sat,sun",
        "within_wh": True,
        "now_local": None,
        "next_window_local": None,
        "off_time": False,
        "reason": "ok",
        "_cached_at": 0.0,
    }
    cache_key = "_guard_status_cache"
    now_ts = _time.time()
    cached = st.session_state.get(cache_key)
    if cached and (now_ts - cached.get("_cached_at", 0)) < ttl_seconds:
        return cached
    try:
        import zoneinfo
        from datetime import datetime, timezone

        from src.config.db_settings import load_effective_settings
        from src.config.settings import load_settings as _load
        from src.repositories.database import get_session_factory, init_db
        from src.repositories.repositories import ConfigRepository
        from src.services.working_hours import (
            is_within_working_hours,
            next_working_time,
        )

        # Base settings for db url / timezone (env-only, fast).
        base_settings = _load()
        init_db(base_settings)
        factory = get_session_factory(base_settings)
        sess = factory()
        try:
            cfg = ConfigRepository(sess)
            ks_row = cfg.get("kill_switch_enabled")
            wh_row = cfg.get("working_hours_enabled")
            wh_start_row = cfg.get("working_hours_start")
            wh_end_row = cfg.get("working_hours_end")
            wh_days_row = cfg.get("working_days")

            out["ks_on"] = (
                ks_row is not None
                and ks_row.config_value is not None
                and ks_row.config_value.strip().lower() in ("true", "1", "yes", "on")
            )
            out["wh_on"] = (
                wh_row is not None
                and wh_row.config_value is not None
                and wh_row.config_value.strip().lower() in ("true", "1", "yes", "on")
            )
            if wh_start_row and wh_start_row.config_value:
                out["wh_start"] = wh_start_row.config_value
            if wh_end_row and wh_end_row.config_value:
                out["wh_end"] = wh_end_row.config_value
            if wh_days_row and wh_days_row.config_value:
                out["wh_days"] = wh_days_row.config_value
        finally:
            sess.close()

        # Build the WH-effective settings object: load_effective_settings()
        # merges env+DB at call time. is_within_working_hours reads from this.
        # This is what fixes the 2026-09-05 bug where the Jobs page showed
        # "ON TIME" because plain load_settings() only returned env defaults
        # (00:00–23:59).
        wh_settings = load_effective_settings()

        # wh_settings is the merged (env+DB) Settings; base_settings only
        # has env values. We use base_settings for db/timezone, wh_settings
        # for the WH check (since DB overrides win for start/end/days).
        tz = zoneinfo.ZoneInfo(base_settings.app_timezone)
        now_utc = datetime.now(timezone.utc)
        now_local = now_utc.astimezone(tz)
        out["now_local"] = now_local

        if out["ks_on"]:
            out["off_time"] = True
            out["reason"] = "kill_switch"
            return out

        within = is_within_working_hours(now_utc, wh_settings, enabled=out["wh_on"])
        out["within_wh"] = within
        if out["wh_on"] and not within:
            out["off_time"] = True
            out["reason"] = "off_hours"
            out["next_window_local"] = next_working_time(
                now_utc, wh_settings, enabled=out["wh_on"]
            ).astimezone(tz)
    except Exception:
        # never break the page
        pass
    # Stamp cache time and store so subsequent calls within ttl_seconds skip
    # the DB roundtrip entirely.
    out["_cached_at"] = now_ts
    st.session_state[cache_key] = out
    return out


def render_guard_banner() -> None:
    """Show a prominent banner at the top of every page when:
    - Kill switch is ON
    - OR Working Hours is enabled AND we're outside the window

    This is the user-requested notification (2026-09-03) so they always know
    why their messages are not going out right now.
    """
    try:
        import streamlit as st  # already imported at top, but keep import for safety

        from src.utils.timezone import format_local

        gs = guard_status()
        if gs["now_local"] is None:
            return
        tz_label = get_settings().app_timezone
        now_str = format_local(gs["now_local"].astimezone(gs["now_local"].tzinfo), tz_label, "%H:%M %z")

        if gs["reason"] == "kill_switch":
            st.error(
                f"**Kill Switch AKTIF** — worker tidak akan mengirim pesan apapun. "
                f"Matikan di **Settings → Guard** untuk melanjutkan. "
                f"(`{now_str}` {tz_label})",
                icon="🛑",
            )
        elif gs["reason"] == "off_hours":
            nxt = gs["next_window_local"]
            nxt_str = nxt.strftime("%a %d %b %H:%M %z") if nxt else "—"
            st.warning(
                f"**OFF Time** — sekarang `{gs['now_local'].strftime('%a %d %b %H:%M %z')}` "
                f"({tz_label}). WH aktif `{gs['wh_start']}–{gs['wh_end']}` "
                f"({gs['wh_days']}). Job akan dijalankan otomatis di jam kerja pada "
                f"`{nxt_str}` ({tz_label}). Resume job tetap bisa diklik tapi recipients "
                f"di-queue ke `scheduled` sampai window berikutnya — tidak ada yang akan "
                f"terkirim sebelum `{nxt_str}`.",
                icon="⏸",
            )
    except Exception:
        # Banner must never break the page render.
        pass


def ensure_db():
    """Ensure DB tables exist and return a session factory."""
    from src.repositories.database import get_session_factory, init_db

    settings = get_settings()
    init_db(settings)
    return get_session_factory(settings)


def _health_badge() -> str:
    """Quick health check for sidebar — non-blocking; green/yellow/red dot.

    Performance: cached in st.session_state for 30 seconds. The original
    implementation made an HTTP call to OpenWA's /health endpoint on EVERY
    sidebar render (every Streamlit rerun = 5-20x per second of activity).
    OpenWA is local but the request still serializes over TCP, hits the
    Node.js server, and acquires a DB connection. 30s is short enough that
    a real outage shows up within a refresh cycle, long enough to drop
    hundreds of redundant calls per minute.

    Issue #16: badge background was light grey on dark sidebar, blending
    into the gradient. We now use saturated state colors with a subtle
    dark border so the badge reads as a status pill at a glance.
    """
    import time as _time

    cache_key = "_openwa_health_cache"
    now_ts = _time.time()
    cached = st.session_state.get(cache_key)
    if cached and (now_ts - cached.get("_at", 0)) < 30:
        return cached["html"]
    try:
        from src.config.settings import load_settings
        from src.integrations.openwa_client import OpenWAClient

        s = load_settings()
        ok = OpenWAClient(s).health_check()
        if ok:
            html = (
                '<span class="wa-badge" style="background:#047857;'
                'color:#fff;border:1px solid rgba(255,255,255,0.15);font-weight:700;">'
                '<span class="wa-badge-dot" style="background:#fff;"></span>'
                ' OpenWA OK</span>'
            )
        else:
            html = (
                '<span class="wa-badge" style="background:#B45309;'
                'color:#fff;border:1px solid rgba(255,255,255,0.15);font-weight:700;">'
                '<span class="wa-badge-dot" style="background:#fff;"></span>'
                ' OpenWA down</span>'
            )
    except Exception:
        html = (
            '<span class="wa-badge" style="background:#475569;color:#CBD5E1;'
            'border:1px solid rgba(255,255,255,0.1);font-weight:700;">'
            '<span class="wa-badge-dot" style="background:#94A3B8;"></span>'
            ' OpenWA —</span>'
        )
    st.session_state[cache_key] = {"html": html, "_at": now_ts, "ok": ok if "ok" in dir() else None}
    return html


def render_sidebar() -> str:
    """Render modern sidebar navigation; returns selected page key.

    Implementation note: nav items are rendered as st.button widgets
    (NOT st.radio) wrapped in a div whose class is set server-side
    based on st.session_state.nav_page. The active class
    `wa-nav-active` carries the green gradient; the rest get
    `wa-nav-item`. This bypasses the Streamlit CSS parser's
    stripping of `:has()` selectors, which silently broke the
    previous st.radio-based active highlight.
    """
    with st.sidebar:
        # Branding
        st.markdown(
            """
<div style="display:flex; align-items:center; gap:12px; padding: 8px 4px 16px 4px;">
  <div style="width:44px; height:44px; border-radius:10px; display:flex; align-items:center; justify-content:center; background: #047857; color:white; font-size:20px; font-weight:900; flex-shrink:0;">💬</div>
  <div>
    <div style="font-size:18px; font-weight:900; color:#F1F5F9; line-height:1;">WA-Bulk</div>
    <div style="font-size:11px; color:#94a3b8; letter-spacing:0.6px; text-transform:uppercase;">WhatsApp Bulk Sender</div>
  </div>
</div>
            """,
            unsafe_allow_html=True,
        )
        st.caption("v0.2 • Personal • Asia/Jakarta", help="Versi & timezone aktif")
        st.markdown(_health_badge(), unsafe_allow_html=True)
        st.divider()

        # Navigation — radio with icon prefix.
        # Implementation note on consistency: we use st.radio (single
        # container for all items) and inject a CSS class `wa-nav-active`
        # on the active item via a server-side selector hack:
        #   1. Below the radio, render a hidden <style> block that
        #      targets the Nth label based on `nav_page`'s index.
        #   2. Each rule sets the gradient background on the matching
        #      label. Since st.radio items are rendered in PAGE_DEFS
        #      order, the Nth-child selector is reliable.
        # The reason for this approach: Streamlit's CSS parser strips
        # `:has()` selectors, and react-markdown strips <script>, so
        # the previous `:has(input:checked)` + JS approach was silently
        # broken. nth-child is a baseline CSS2 selector that the parser
        # definitely supports.
        keys = [k for k, _, _ in PAGE_DEFS]

        if "nav_page" not in st.session_state:
            st.session_state.nav_page = "Upload & Create Job"
        if st.session_state.nav_page not in keys:
            st.session_state.nav_page = "Upload & Create Job"
        active = st.session_state.nav_page

        def _on_nav_change() -> None:
            st.session_state.nav_page = st.session_state.nav_radio

        # Bidirectional sync: force nav_radio to match nav_page so the
        # radio widget renders with the correct active index on the very
        # first paint (after reload) and after any external nav_page change.
        if st.session_state.get("nav_radio") != st.session_state.nav_page:
            st.session_state.nav_radio = st.session_state.nav_page

        # Track the page the nth-child active-style CSS was last generated
        # for. When nav_page changes between reruns, the stale CSS block
        # (which targets the OLD index) lingers because the global
        # _inject_css() is guarded and won't re-fire. We reset
        # _css_injected so set_up_page() re-injects the sidebar CSS on the
        # next rerun AND the fresh nth-child rule targets the new index.
        prev_page = st.session_state.get("_css_page")
        if prev_page is not None and prev_page != active:
            st.session_state["_css_injected"] = False
        st.session_state["_css_page"] = active

        def _fmt(k: str) -> str:
            return f"{ICON_MAP.get(k, '•')}  {k}"

        st.radio(
            "Navigasi",
            keys,
            index=keys.index(active),
            format_func=_fmt,
            label_visibility="collapsed",
            key="nav_radio",
            on_change=_on_nav_change,
        )

        # Generate nth-child CSS rule for the ACTIVE position only.
        # We can't use `:has()` (stripped by Streamlit's CSS parser) or
        # `:checked` (Streamlit doesn't preserve the `checked` attribute
        # reliably across renders), so we use nth-child targeting with
        # a server-set index. The active item gets the green gradient;
        # the others stay uniform via the base rules in _inject_css.
        active_idx = keys.index(active)
        # Build a rule like:
        #   [data-testid="stSidebar"] [role="radiogroup"] > label:nth-child(N) { ... gradient ... }
        # Streamlit renders each radio item as either `> label` or `> div`
        # depending on render path. We cover both with two selectors.
        # Streamlit 1.49 DOM: stRadio > [role=radiogroup] > DIV > LABEL,
        # i.e. each radio item is wrapped in an inner div and is NOT a direct
        # child of the radiogroup. Target the wrapper div (which carries the
        # visible background) in the wrapped layout, plus the legacy
        # direct-child layout, using the same nth-child index.
        # Specificity: the base pill rule in _inject_css() sets
        # `background: rgba(255,255,255,0.04)` on the same elements with the
        # same specificity. Equal specificity loses to source order, and the
        # base rule's <style> block is emitted after this one, so the active
        # gradient needs a strictly higher specificity — anchor on the
        # .stRadio wrapper ancestor (always present in Streamlit's radio
        # widget) to beat the base rule.
        selectors = (
            f'[data-testid="stSidebar"] div.stRadio [role="radiogroup"] > div:nth-child({active_idx+1}), '
            f'[data-testid="stSidebar"] div.stRadio [role="radiogroup"] > div:nth-child({active_idx+1}) label, '
            f'[data-testid="stSidebar"] div.stRadio [role="radiogroup"] > label:nth-child({active_idx+1})'
        )
        base = (
            'background: linear-gradient(135deg, #047857 0%, #036C5B 100%) !important;'
            'border-color: rgba(255,255,255,0.12) !important;'
            'color: #FFFFFF !important;'
        )
        active_style = (
            f"<style>\n{selectors} {{ {base} }}\n"
            f"{selectors} p {{ color: #FFFFFF !important; font-weight: 700 !important; }}\n"
            f"</style>"
        )

        # Render the active-style block right after the radio. The rule
        # uses nth-child which DOES survive Streamlit's CSS parser. The
        # active_idx is server-side state (st.session_state.nav_page),
        # so this is consistent across renders.
        st.markdown(active_style, unsafe_allow_html=True)

        st.divider()
        st.markdown(
            """
<div class="wa-sidebar-footer-caption" style="font-size:11px; color:#cbd5e1; line-height:1.6;">
<b style="color:#ffffff;">Alur:</b> Upload → Validasi → Create Job → Worker kirim<br/>
<span style="color:#94a3b8;">Guard:</span> rate limit, jitter, cooldown, kill-switch<br/>
<a href="https://github.com" style="color:#CBD5E1; text-decoration:none;">Docs</a> • <span style="color:#94a3b8;">MVP 0.2</span>
</div>
            """,
            unsafe_allow_html=True,
        )
        # Quick actions — with aria-label (Issue #13) so screen readers
        # announce the icon button's purpose. Streamlit's `help=` only sets
        # the title attribute (visible on hover) but no aria-label.
        col_a, col_b = st.columns(2)
        with col_a:
            st.markdown(
                "<button class='wa-sidebar-btn' aria-label='Refresh app' "
                "onclick=\"window.parent.location.reload()\">🔄</button>",
                unsafe_allow_html=True,
            )
        with col_b:
            st.markdown(
                "<button class='wa-sidebar-btn' aria-label='Buka docs/runbook' "
                "onclick=\"alert('Lihat docs/runbook.md di D:\\\\project\\\\WA-Bulk')\">📖</button>",
                unsafe_allow_html=True,
            )

        # Drop the sidebar tagline here — Issue #18: it duplicated the
        # global footer in app.py. The "Alur" caption above carries the
        # only sidebar-specific text. Keeping the brand mark in one place
        # avoids the "built 4 life 🫶✨🚀" rendering twice on every page.

    return st.session_state.nav_page


def render_page_header(title: str, subtitle: str = "", icon: str = "") -> None:
    """Reusable page header with logo block — call at top of each page.

    Icon resolution order:
      1. Explicit `icon` arg (caller override)
      2. ICON_MAP[title] — single source of truth from PAGE_DEFS
      3. Fallback "💬"

    Passing icon explicitly is now optional and discouraged — it duplicates
    the source-of-truth emoji in PAGE_DEFS and creates drift risk if a page
    is renamed. The arg is kept for backward compatibility (and to allow a
    sub-page variant like "Scheduler / Queue Monitor" to use a different
    glyph), but most pages should omit it.
    """
    ic = icon or ICON_MAP.get(title, "💬")
    st.markdown(
        f"""
<div class="wa-header">
  <div class="wa-logo">{ic}</div>
  <div>
    <div class="wa-title">{title}</div>
    <div class="wa-subtitle">{subtitle}</div>
  </div>
</div>
        """,
        unsafe_allow_html=True,
    )


def empty_state(emoji: str, title: str, hint: str, action_hint: str = "") -> None:
    """Reusable empty state — emoji + heading + hint + optional next-step.

    Shared by Jobs, Job Detail, Upload, and Scheduler. Uses the `.wa-empty`
    CSS class so all empty states are visually identical.
    """
    # Hint text carries inline markdown (**bold**, `code`). It is interpolated
    # into raw HTML below, where Streamlit will not parse markdown for us, so
    # convert the two constructs callers actually use. Everything else passes
    # through untouched.
    def _md_to_html(text: str) -> str:
        import re as _re

        text = _re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", text)
        text = _re.sub(r"`([^`]+)`", r"<code>\1</code>", text)
        return text

    action_html = (
        f'<div class="wa-empty-action">{_md_to_html(action_hint)}</div>' if action_hint else ""
    )
    st.markdown(
        f"""<div class="wa-empty">
<div class="wa-empty-icon">{emoji}</div>
<div class="wa-empty-title">{title}</div>
<div class="wa-empty-hint">{_md_to_html(hint)}</div>
{action_html}
</div>""",
        unsafe_allow_html=True,
    )


def alert_card(level: str, title: str, detail: str = "") -> str:
    """Reusable alert card HTML — level: 'danger', 'success', 'warning'.

    Returns HTML string for use with unsafe_allow_html=True.
    Uses `.wa-alert-card` CSS classes for consistent styling.
    """
    cls = f"wa-alert-{level}"
    detail_html = f"<br/><span>{detail}</span>" if detail else ""
    return (
        f'<div class="wa-alert-card {cls}">'
        f"<b>{title}</b>{detail_html}"
        f"</div>"
    )


def status_badge(status: str, prefix: str = "●") -> str:
    """Return HTML status pill styled with dark-first design tokens."""
    s = (status or "").lower()
    if s in ("sent", "delivered", "read", "completed"):
        cls = "wa-pill-success"
    elif s in ("queued", "running", "sending", "scheduled", "pending"):
        cls = "wa-pill-info"
    elif s in ("failed", "blocked", "invalid", "cancelled", "completed_with_errors"):
        cls = "wa-pill-error"
    elif s in ("paused", "unknown", "draft"):
        cls = "wa-pill-warning"
    else:
        cls = "wa-pill-neutral"
    label = f"{prefix} {status.upper()}" if prefix else status.upper()
    return f'<span class="wa-status-pill {cls}">{label}</span>'


def truncate_utf8(text: str, max_chars: int, ellipsis: str = "…") -> str:
    """Truncate text at a UTF-8 safe boundary, appending ellipsis if cut.

    Streamlit dataframe cell truncation must respect character (not byte) boundaries
    to avoid rendering broken characters. Walks back from `max_chars` until the
    position is a valid char start (high bit not set, or valid 2/3/4-byte sequence
    head), then appends `ellipsis` if the original was longer.
    """
    if not text or len(text) <= max_chars:
        return text
    # Find safe boundary — strip incomplete trailing UTF-8 sequence
    cut = max_chars
    while cut > 0:
        ch = text[cut]
        # ord(ch) for a UTF-8 continuation byte (10xxxxxx) without head is invalid
        # when accessed as a Python str, but slicing already decodes; we check
        # if cutting here would orphan a surrogate / split surrogate pair
        if ord(ch) < 0xDC80 or ord(ch) > 0xDCFF:  # not low surrogate
            break
        cut -= 1
    return text[:cut].rstrip() + ellipsis
