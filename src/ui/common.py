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
    transition: background 0.15s ease, border-color 0.15s ease, box-shadow 0.15s ease, color 0.15s ease;
}
/* Active state — broad selector coverage so style sticks across all
   Streamlit re-render paths (label wrapper, div wrapper, or direct input).
   Three layered selectors to defeat any DOM mutation between navigations. */
[data-testid="stSidebar"] div[role="radiogroup"] > label:has(input:checked),
[data-testid="stSidebar"] div[role="radiogroup"] > div:has(input:checked),
[data-testid="stSidebar"] div[role="radiogroup"] > div > label:has(input:checked) {
    background: linear-gradient(90deg, #22c55e 0%, #16a34a 100%) !important;
    border-color: rgba(255,255,255,0.18) !important;
    box-shadow: 0 4px 12px rgba(34,197,94,0.30) !important;
    color: white !important;
}
[data-testid="stSidebar"] div[role="radiogroup"] > label:has(input:checked) p,
[data-testid="stSidebar"] div[role="radiogroup"] > div:has(input:checked) p,
[data-testid="stSidebar"] div[role="radiogroup"] > div > label:has(input:checked) p {
    color: white !important;
    font-weight: 600 !important;
}
/* Belt-and-suspenders: even if Streamlit nukes :has() support or re-renders
   the input without the parent label match, force the active input itself
   to render with our highlight via the inline style fallback below. */
[data-testid="stSidebar"] div[role="radiogroup"] input:checked + div,
[data-testid="stSidebar"] div[role="radiogroup"] input:checked ~ * {
    color: white !important;
}
/* Extra insurance: hide the native radio circle to avoid double visual (red dot + gradient) */
[data-testid="stSidebar"] div[role="radiogroup"] > label:has(input:checked) > div:first-child,
[data-testid="stSidebar"] div[role="radiogroup"] > div:has(input:checked) > div:first-child {
    background: rgba(255,255,255,0.4) !important;
    border-color: white !important;
}
/* HIDE the radio circle entirely (the red dot) so only our gradient label is
   visible. The native circle is the source of the "red dot" visual inconsistency
   between fresh-load and post-nav-switch. We keep the input functional (still
   clickable) but visually zero it out. */
[data-testid="stSidebar"] div[role="radiogroup"] > label > div:first-child,
[data-testid="stSidebar"] div[role="radiogroup"] > div > div:first-child {
    width: 0 !important;
    height: 0 !important;
    min-width: 0 !important;
    min-height: 0 !important;
    margin: 0 !important;
    padding: 0 !important;
    border: none !important;
    background: transparent !important;
    opacity: 0 !important;
}
/* Adjust label padding to compensate for hidden circle so layout stays tight */
[data-testid="stSidebar"] div[role="radiogroup"] > label,
[data-testid="stSidebar"] div[role="radiogroup"] > div {
    padding-left: 14px !important;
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
    """Quick health check for sidebar — non-blocking; green/yellow/red dot.

    Performance: cached in st.session_state for 30 seconds. The original
    implementation made an HTTP call to OpenWA's /health endpoint on EVERY
    sidebar render (every Streamlit rerun = 5-20x per second of activity).
    OpenWA is local but the request still serializes over TCP, hits the
    Node.js server, and acquires a DB connection. 30s is short enough that
    a real outage shows up within a refresh cycle, long enough to drop
    hundreds of redundant calls per minute.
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
            html = '<span class="wa-badge"><span class="wa-badge-dot" style="background:#22c55e"></span> OpenWA OK</span>'
        else:
            html = '<span class="wa-badge"><span class="wa-badge-dot" style="background:#f59e0b"></span> OpenWA down</span>'
    except Exception:
        html = '<span class="wa-badge"><span class="wa-badge-dot" style="background:#94a3b8"></span> OpenWA —</span>'
    st.session_state[cache_key] = {"html": html, "_at": now_ts, "ok": ok if "ok" in dir() else None}
    return html


def render_sidebar() -> str:
    """Render modern sidebar navigation; returns selected page key.

    Note: nav-specific CSS rules (gradient pill, hide radio circle) are
    injected via JS at the END of this function, not via st.markdown("<style>").
    Streamlit strips <style> content when rendered inside `with st.sidebar:`
    context (security/sandbox), so a Python-side CSS injection would silently
    no-op. JS injection is the only reliable way to keep the rules persistent
    across Streamlit re-renders that wipe out inline CSS.
    """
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

        # FIX nav-1click: gunakan on_change callback untuk sinkronkan session_state
        # dengan widget click SECARA SYNCHRONOUS (sebelum rerun). Sebelumnya `index=`
        # memaksa radio display value dari session_state, yang menciptakan race
        # condition: click pertama kirim widget value baru, tapi `index=` memaksa
        # UI render dengan value lama, sehingga user harus klik 2x.
        # Dengan callback, nav_page di-update sebelum server process, sehingga
        # 1 klik = 1 perpindahan halaman.
        def _on_nav_change() -> None:
            st.session_state.nav_page = st.session_state.nav_radio

        # Sinkronkan widget value (nav_radio) dengan nav_page SETIAP RERUN.
        # Ini menjamin konsistensi antara session_state.nav_page (yang bisa
        # diubah via button "Lihat di Jobs") dan widget internal state.
        # Jika tidak sinkron, Streamlit bisa nge-render radio dengan value
        # yang konflik dengan index= dan nge-emit warning.
        if "nav_radio" in st.session_state and st.session_state.nav_radio != st.session_state.nav_page:
            # Jika button external sudah set nav_page, override widget state
            st.session_state.nav_radio = st.session_state.nav_page

        page = st.radio(
            "Navigasi",
            keys,
            index=keys.index(st.session_state.nav_page),
            format_func=_fmt,
            label_visibility="collapsed",
            key="nav_radio",
            on_change=_on_nav_change,
        )

        # Belt-and-suspenders JS: Streamlit's :has() CSS selector can miss after
        # page re-render (the radio input wrapper sometimes changes from <label>
        # to <div>). This JS walks the DOM and force-applies the gradient to the
        # current checked radio's nearest wrapper. Uses r.checked (not r.value
        # which is integer index, not page name) for active detection. Runs
        # immediately + at 100/500/1500ms and on DOM mutations inside the
        # radiogroup. Pure cosmetic — silent fail on error.
        st.markdown(
            f"""
<script>
(function() {{
  const ACTIVE = {st.session_state.nav_page!r};
  const GRAD = 'linear-gradient(90deg, #22c55e 0%, #16a34a 100%)';
  const SHADOW = '0 4px 12px rgba(34,197,94,0.30)';
  // First: inject nav CSS into <head> via DOM. Streamlit's st.markdown
  // strips <style> content inside `with st.sidebar:` context, but raw
  // DOM manipulation is NOT sanitized — appending a <style> element
  // to document.head survives every Streamlit re-render.
  const NAV_CSS = `
    [data-testid="stSidebar"] div[role="radiogroup"] > label:has(input:checked),
    [data-testid="stSidebar"] div[role="radiogroup"] > div:has(input:checked),
    [data-testid="stSidebar"] div[role="radiogroup"] > div > label:has(input:checked) {{
      background: linear-gradient(90deg, #22c55e 0%, #16a34a 100%) !important;
      border-color: rgba(255,255,255,0.18) !important;
      box-shadow: 0 4px 12px rgba(34,197,94,0.30) !important;
      color: white !important;
    }}
    [data-testid="stSidebar"] div[role="radiogroup"] > label:has(input:checked) p,
    [data-testid="stSidebar"] div[role="radiogroup"] > div:has(input:checked) p,
    [data-testid="stSidebar"] div[role="radiogroup"] > div > label:has(input:checked) p {{
      color: white !important;
      font-weight: 600 !important;
    }}
    [data-testid="stSidebar"] div[role="radiogroup"] > label > div:first-child,
    [data-testid="stSidebar"] div[role="radiogroup"] > div > div:first-child {{
      width: 0 !important; height: 0 !important; min-width: 0 !important; min-height: 0 !important;
      margin: 0 !important; padding: 0 !important; border: none !important;
      background: transparent !important; opacity: 0 !important;
    }}
    [data-testid="stSidebar"] div[role="radiogroup"] > label,
    [data-testid="stSidebar"] div[role="radiogroup"] > div {{
      padding-left: 14px !important;
    }}
  `;
  (function injectNavCss() {{
    if (document.getElementById('wa-nav-css')) return;  // already injected
    const style = document.createElement('style');
    style.id = 'wa-nav-css';
    style.textContent = NAV_CSS;
    document.head.appendChild(style);
  }})();
  function apply() {{
    try {{
      const group = document.querySelector('[data-testid=stSidebar] [role=radiogroup]');
      if (!group) return;
      const radios = group.querySelectorAll('input[type=radio]');
      radios.forEach(r => {{
        const wrap = r.closest('label') || r.closest('div');
        if (!wrap) return;
        // CRITICAL: r.value is integer index (0,1,2...) not page name.
        // Use r.checked (boolean) for active detection.
        const isActive = r.checked;
        if (isActive) {{
          wrap.style.background = GRAD;
          wrap.style.borderColor = 'rgba(255,255,255,0.18)';
          wrap.style.boxShadow = SHADOW;
          wrap.style.color = 'white';
          const p = wrap.querySelector('p');
          if (p) {{ p.style.color = 'white'; p.style.fontWeight = '600'; }}
        }} else {{
          // reset inline so :has() CSS can take over for hover etc.
          wrap.style.background = '';
          wrap.style.borderColor = '';
          wrap.style.boxShadow = '';
          wrap.style.color = '';
          const p = wrap.querySelector('p');
          if (p) {{ p.style.color = ''; p.style.fontWeight = ''; }}
        }}
      }});
    }} catch (e) {{ /* swallow — cosmetic only */ }}
  }}
  apply();
  setTimeout(apply, 100);
  setTimeout(apply, 500);
  setTimeout(apply, 1500);
  // MutationObserver: catch any DOM mutation inside the radiogroup
  // (input.checked changes don't fire childList/subtree, but
  // Streamlit partial re-render does replace nodes — that's what
  // nuked our inline style in earlier tests)
  try {{
    const group = document.querySelector('[data-testid=stSidebar] [role=radiogroup]');
    if (group && !group.__waNavObserver) {{
      const obs = new MutationObserver(() => apply());
      obs.observe(group, {{ childList: true, subtree: true, attributes: true, attributeFilter: ['style', 'class'] }});
      group.__waNavObserver = obs;
    }}
  }} catch (e) {{ /* MutationObserver unavailable, fall back to setTimeout */ }}
  // Also poll input.checked every 200ms for 3s — belt-and-suspenders for
  // cases where neither MutationObserver nor setTimeout catches the state flip
  let pollCount = 0;
  const poll = setInterval(() => {{
    apply();
    pollCount++;
    if (pollCount >= 15) clearInterval(poll);
  }}, 200);
}})();
</script>
""",
            unsafe_allow_html=True,
        )

        page = st.session_state.nav_page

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
