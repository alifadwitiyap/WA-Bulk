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
    ("Job Detail", "🔍", "Job Detail"),
    ("Scheduler / Queue", "⚙️", "Scheduler / Queue"),
    ("Settings", "🛠️", "Settings"),
    ("Logs / Audit", "📜", "Logs / Audit"),
    ("Setup", "🧭", "Setup"),
]

ICON_MAP = {key: icon for key, icon, _ in PAGE_DEFS}
LABEL_MAP = {key: label for key, _, label in PAGE_DEFS}


def _inject_css() -> None:
    """Inject global CSS for modern look. Called once per session.

    Guarded against re-injection because Streamlit reruns this module top-to-bottom
    on every widget interaction. Without the guard, the inline <style> block
    accumulates in the DOM (~600 copies after extended sessions) and pushes
    real widgets off-screen, making the main panel appear blank.
    """
    if st.session_state.get("_css_injected"):
        return
    st.session_state["_css_injected"] = True
    st.markdown(
        """
<style>
/* Sidebar branding - dark gradient */
[data-testid="stSidebar"] {
    background: linear-gradient(180deg, #0f172a 0%, #1e293b 55%, #0f172a 100%);
    border-right: 1px solid rgba(255,255,255,0.06);
}
[data-testid="stSidebar"] * {
    color: #e2e8f0;
}
[data-testid="stSidebar"] h1, [data-testid="stSidebar"] h2, [data-testid="stSidebar"] h3 {
    color: #f8fafc !important;
}
/* Radio nav - pill style */
[data-testid="stSidebar"] div[role="radiogroup"] > label {
    background: rgba(255,255,255,0.04);
    border: 1px solid rgba(255,255,255,0.06);
    border-radius: 10px;
    padding: 10px 14px;
    margin-bottom: 8px;
    transition: all 0.15s ease;
}
[data-testid="stSidebar"] div[role="radiogroup"] > label:has(input:checked) {
    background: linear-gradient(90deg, #22c55e 0%, #16a34a 100%);
    border-color: rgba(255,255,255,0.15);
    box-shadow: 0 4px 12px rgba(34,197,94,0.25);
}
[data-testid="stSidebar"] div[role="radiogroup"] > label:has(input:checked) p {
    color: white !important;
    font-weight: 600;
}
[data-testid="stSidebar"] div[role="radiogroup"] > label:hover {
    background: rgba(255,255,255,0.08);
    transform: translateX(2px);
}
/* Metric cards */
[data-testid="stMetric"] {
    background: white;
    border: 1px solid #e2e8f0;
    border-radius: 14px;
    padding: 16px 18px;
    box-shadow: 0 2px 10px rgba(0,0,0,0.06);
}
[data-testid="stMetric"] label {
    color: #64748b !important;
    font-size: 12px !important;
    letter-spacing: 0.5px;
    text-transform: uppercase;
}
[data-testid="stMetricValue"] {
    color: #0f172a !important;
}
/* Buttons - rounded */
.stButton > button {
    border-radius: 10px;
    font-weight: 600;
    border: none;
    padding: 10px 18px;
    transition: all 0.15s ease;
}
.stButton > button[kind="primary"] {
    background: linear-gradient(90deg, #22c55e, #16a34a);
    color: white;
    box-shadow: 0 4px 12px rgba(34,197,94,0.3);
}
.stButton > button:hover {
    transform: translateY(-1px);
    box-shadow: 0 6px 16px rgba(0,0,0,0.12);
}
/* Dataframes - rounded */
[data-testid="stDataFrame"] {
    border-radius: 12px;
    overflow: hidden;
    border: 1px solid #e2e8f0;
}
/* Info/success boxes */
[data-testid="stAlert"] {
    border-radius: 12px;
}
/* Expander */
.streamlit-expanderHeader {
    border-radius: 10px;
    background: #f8fafc;
}
/* Header */
.wa-header {
    display:flex; align-items:center; gap:14px;
    padding: 10px 0 18px 0;
    border-bottom: 1px solid #e2e8f0;
    margin-bottom: 18px;
}
.wa-logo {
    width:44px; height:44px; border-radius:12px;
    display:flex; align-items:center; justify-content:center;
    background: linear-gradient(135deg, #22c55e 0%, #0ea5e9 100%);
    color: white; font-size:22px; font-weight:800;
    box-shadow: 0 6px 16px rgba(34,197,94,0.3);
}
.wa-title { font-size:20px; font-weight:800; color:#0f172a; line-height:1.1; }
.wa-subtitle { font-size:12px; color:#64748b; letter-spacing:0.4px; }
.wa-badge {
    display:inline-flex; align-items:center; gap:6px;
    background:#f1f5f9; color:#334155; font-size:11px; font-weight:600;
    padding:4px 10px; border-radius:999px; border:1px solid #e2e8f0;
}
.wa-badge-dot { width:8px; height:8px; border-radius:999px; background:#22c55e; box-shadow:0 0 0 4px rgba(34,197,94,0.15); }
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
    if "settings" not in st.session_state:
        try:
            from src.config.settings import load_settings

            st.session_state.settings = load_settings()
        except Exception:
            pass
    # Guard banner — must come AFTER set_page_config but BEFORE page body
    render_guard_banner()


def get_settings():
    set_up_page()
    return st.session_state.get("settings")


def guard_status() -> dict:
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

    Used by the top-of-page banner and the dashboard job-row OFF Time badge.
    Safe to call from any page; never raises.
    """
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
    }
    try:
        import zoneinfo
        from datetime import datetime, timezone

        from src.config.settings import load_settings as _load
        from src.repositories.database import get_session_factory, init_db
        from src.repositories.repositories import ConfigRepository
        from src.services.working_hours import (
            is_within_working_hours,
            next_working_time,
        )

        settings = _load()
        init_db(settings)
        factory = get_session_factory(settings)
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

        tz = zoneinfo.ZoneInfo(settings.app_timezone)
        now_utc = datetime.now(timezone.utc)
        now_local = now_utc.astimezone(tz)
        out["now_local"] = now_local

        if out["ks_on"]:
            out["off_time"] = True
            out["reason"] = "kill_switch"
            return out

        within = is_within_working_hours(now_utc, settings, enabled=out["wh_on"])
        out["within_wh"] = within
        if out["wh_on"] and not within:
            out["off_time"] = True
            out["reason"] = "off_hours"
            out["next_window_local"] = next_working_time(
                now_utc, settings, enabled=out["wh_on"]
            ).astimezone(tz)
    except Exception:
        # never break the page
        pass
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
                f"🛑 **Kill Switch AKTIF** — worker tidak akan mengirim pesan apapun. "
                f"Matikan di **Settings → Guard** untuk melanjutkan. "
                f"(`{now_str}` {tz_label})",
                icon="🛑",
            )
        elif gs["reason"] == "off_hours":
            nxt = gs["next_window_local"]
            nxt_str = nxt.strftime("%a %d %b %H:%M %z") if nxt else "—"
            st.warning(
                f"⏸ **OFF Time** — sekarang `{gs['now_local'].strftime('%a %d %b %H:%M %z')}` "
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
    """Quick health check for sidebar — non-blocking; green/yellow/red dot."""
    try:
        from src.config.settings import load_settings
        from src.integrations.openwa_client import OpenWAClient

        s = load_settings()
        ok = OpenWAClient(s).health_check()
        if ok:
            return '<span class="wa-badge"><span class="wa-badge-dot" style="background:#22c55e"></span> OpenWA OK</span>'
        return '<span class="wa-badge"><span class="wa-badge-dot" style="background:#f59e0b"></span> OpenWA down</span>'
    except Exception:
        return '<span class="wa-badge"><span class="wa-badge-dot" style="background:#94a3b8"></span> OpenWA —</span>'


def render_sidebar() -> str:
    """Render modern sidebar navigation; returns selected page key."""
    with st.sidebar:
        # Branding
        st.markdown(
            """
<div style="display:flex; align-items:center; gap:12px; padding: 6px 2px 14px 2px;">
  <div style="width:42px; height:42px; border-radius:12px; display:flex; align-items:center; justify-content:center; background: linear-gradient(135deg, #22c55e, #0ea5e9); color:white; font-size:20px; font-weight:900; box-shadow:0 6px 16px rgba(34,197,94,0.35);">💬</div>
  <div>
    <div style="font-size:18px; font-weight:900; color:#f8fafc; line-height:1;">WA-Bulk</div>
    <div style="font-size:11px; color:#94a3b8; letter-spacing:0.6px; text-transform:uppercase;">WhatsApp Bulk Sender</div>
  </div>
</div>
            """,
            unsafe_allow_html=True,
        )
        st.caption("v0.2 • Personal • Asia/Jakarta")
        st.markdown(_health_badge(), unsafe_allow_html=True)
        st.divider()

        # Navigation — radio with icon prefix
        keys = [k for k, _, _ in PAGE_DEFS]

        def _fmt(k: str) -> str:
            return f"{ICON_MAP.get(k, '•')}  {k}"

        # preserve selection across reruns — default: Upload & Create Job (user request, Setup paling bawah)
        if "nav_page" not in st.session_state:
            st.session_state.nav_page = "Upload & Create Job"
        # migrate old default "Setup" yang mungkin kesimpan di session
        if st.session_state.nav_page == "Setup" and "nav_page_migrated" not in st.session_state:
            # jangan auto pindah jika user memang sengaja buka Setup, hanya untuk fresh load
            pass
        # jika nav_page tidak ada di PAGE_DEFS (mis. rename), fallback ke Upload
        if st.session_state.nav_page not in keys:
            st.session_state.nav_page = "Upload & Create Job"
        # PENTING: index= harus pakai session_state.nav_page, kalau tidak "Lihat di Jobs / Lihat Detail"
        # button (yang set st.session_state.nav_page) diabaikan karena radio pakai key sendiri.
        page = st.radio(
            "Navigasi",
            keys,
            index=keys.index(st.session_state.nav_page),
            format_func=_fmt,
            label_visibility="collapsed",
            key="nav_radio",
        )
        st.session_state.nav_page = page

        st.divider()
        st.markdown(
            """
<div style="font-size:11px; color:#94a3b8; line-height:1.6;">
<b style="color:#e2e8f0;">Alur:</b> Upload → Validasi → Create Job → Worker kirim<br/>
<span style="color:#64748b;">Guard:</span> rate limit, jitter, cooldown, kill-switch<br/>
<a href="https://github.com" style="color:#38bdf8; text-decoration:none;">Docs</a> • <span style="color:#475569;">MVP 0.2</span>
</div>
            """,
            unsafe_allow_html=True,
        )
        # Quick actions
        col_a, col_b = st.columns(2)
        with col_a:
            if st.button("🔄", help="Refresh app", use_container_width=True):
                st.rerun()
        with col_b:
            if st.button("📖", help="Buka docs/runbook", use_container_width=True):
                st.toast("Lihat docs/runbook.md di D:\\project\\WA-Bulk")

        st.markdown(
            """<div style="text-align:center; padding:10px 0 2px 0; color:#64748b; font-size:11px; border-top:1px solid rgba(255,255,255,0.06); margin-top:12px;">
        built 4 life <span style="font-size:13px;">🫶✨🚀</span>
        </div>""",
            unsafe_allow_html=True,
        )

    return st.session_state.nav_page


def render_page_header(title: str, subtitle: str = "", icon: str = "") -> None:
    """Reusable page header with logo block — call at top of each page."""
    ic = icon or "💬"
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


def status_color(status: str) -> str:
    """Return CSS color for a job/recipient status (used in badges)."""
    s = status.lower()
    if s in ("sent", "delivered", "read", "completed"):
        return "#16a34a"
    if s in ("queued", "running", "sending", "scheduled", "pending"):
        return "#0ea5e9"
    if s in ("failed", "blocked", "invalid", "cancelled", "completed_with_errors"):
        return "#ef4444"
    if s in ("paused", "unknown", "draft"):
        return "#f59e0b"
    return "#64748b"
