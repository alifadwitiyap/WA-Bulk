"""Dashboard pages: Jobs list, Job Detail, Scheduler monitor (E10) — polished."""
from __future__ import annotations

import pandas as pd
import streamlit as st

from src.ui.common import ensure_db, get_settings, render_page_header, status_color, truncate_utf8


def _session():
    return ensure_db()()


def _empty_state(emoji: str, title: str, hint: str, action_hint: str = ""):
    """Nice empty state — emoji + heading + hint + optional next-step.

    Shared by render_jobs() and render_job_detail(). Scheduler keeps its own
    inline markup (different copy + worker-poll explainer).
    """
    st.markdown(
        f"""<div style="text-align:center; padding: 22px 18px; background:#1E293B; border:1px dashed #334155; border-radius:14px; color:#94A3B8; margin: 8px 0 14px 0;">
<div style="font-size:36px; line-height:1; margin-bottom:8px;">{emoji}</div>
<div style="font-weight:700; color:#F1F5F9; font-size:15px; margin-bottom:4px;">{title}</div>
<div style="font-size:13px; color:#64748b;">{hint}</div>
{f'<div style="font-size:12px; color:#94a3b8; margin-top:8px; font-style:italic;">{action_hint}</div>' if action_hint else ''}
</div>""",
        unsafe_allow_html=True,
    )


# ── Jobs ────────────────────────────────────────────────────────────────────
def render_jobs():
    render_page_header("Jobs", "Daftar & kontrol semua job bulk — pause / resume / cancel", "📋")
    settings = get_settings()
    session = _session()
    try:
        from src.repositories.repositories import JobRepository

        jobs = JobRepository(session).list_jobs(limit=200)
        if not jobs:
            _empty_state(
                "📋",
                "Belum ada job",
                "Mulai dari menu **📤 Upload & Create Job** di sidebar.",
                "Upload Excel/CSV dengan kolom `phone_number`, `message`, `send_at` (opsional).",
            )
            return

        # OFF Time label — checked once, used for badges + Resume-disable + tooltip.
        # Reuse the central guard_status() helper from common.py.
        from src.ui.common import guard_status

        gs = guard_status()
        off_time = gs["off_time"]
        nxt_str = (
            gs["next_window_local"].strftime("%a %d %b %H:%M %z")
            if gs["next_window_local"]
            else "—"
        )
        tz_label = settings.app_timezone
        if off_time and gs["reason"] == "kill_switch":
            off_chip = '<span style="display:inline-block; padding:4px 10px; border-radius:999px; background:#450A0A; color:#FCA5A5; font-weight:700; border:1px solid #7F1D1D; font-size:12px;">⛔ KILL SWITCH</span>'
            off_tooltip = "Kill switch AKTIF — worker tidak akan mengirim sampai dimatikan di Settings."
        elif off_time and gs["reason"] == "off_hours":
            off_chip = (
                f'<span style="display:inline-block; padding:4px 10px; border-radius:999px; '
                f'background:#451A03; color:#FCD34D; font-weight:700; border:1px solid #78350F; '
                f'font-size:12px;" '
                f'title="Luar jam kerja {gs["wh_start"]}\u2013{gs["wh_end"]} ({tz_label}) — '
                f'Job akan dikirim otomatis pada {nxt_str}">'
                f'\u23f8 OFF TIME</span>'
            )
            off_tooltip = (
                f"Luar jam kerja {gs['wh_start']}–{gs['wh_end']} ({tz_label}). "
                f"Job akan dijalankan otomatis pada {nxt_str} ({tz_label}). "
                f"Resume job akan defer recipients ke `scheduled` sampai window berikutnya."
            )
        else:
            off_chip = '<span style="display:inline-block; padding:4px 10px; border-radius:999px; background:#052E16; color:#86EFAC; font-weight:700; border:1px solid #166534; font-size:12px;">✅ ON TIME</span>'
            off_tooltip = f"Sedang dalam jam kerja ({tz_label}) — worker siap mengirim."

        # Top metrics
        total = len(jobs)
        queued = sum(1 for j in jobs if j.status == "queued")
        running = sum(1 for j in jobs if j.status == "running")
        completed = sum(1 for j in jobs if j.status in ("completed", "completed_with_errors"))
        failed_jobs = sum(1 for j in jobs if j.status in ("failed", "blocked"))
        c1, c2, c3, c4, c5 = st.columns(5)
        c1.metric("Total Jobs", total)
        c2.metric("Queued", queued)
        c3.metric("Running", running)
        c4.metric("Completed", completed)
        c5.metric("Blocked/Failed", failed_jobs)

        # OFF Time chip — at the top of the page
        st.markdown(off_chip, unsafe_allow_html=True)
        st.caption(off_tooltip)

        # Table
        from src.utils.timezone import to_local

        tz = settings.app_timezone
        rows = []
        for j in jobs:
            # Cap displayed pct at 100 — invariant sent_count<=total_recipients
            # can be temporarily violated by worker ordering or duplicate rows;
            # never let the bar overflow visually.
            denom = max(j.total_recipients, 1)
            pct = min(j.sent_count / denom * 100, 100.0) if j.total_recipients else 0
            rows.append(
                {
                    "ID": j.id,
                    "Nama Job": j.name,
                    "Status": j.status,
                    "Total": j.total_recipients,
                    "Terkirim": j.sent_count,
                    "Gagal": j.failed_count,
                    # Single progress column: numeric 0-100 bound to a ProgressColumn
                    # (no separate text "X/Y (Z%)" — the bar carries the visual,
                    # Terkirim carries the count). Replaces the old duplicated header
                    # bug where literal "Progress" and "Progress%" both rendered.
                    "Progress%": pct,
                    "Dibuat": to_local(j.created_at, tz),
                }
            )
        df = pd.DataFrame(rows)

        # Status filter + search
        f1, f2, f3 = st.columns([1.2, 1.2, 0.8])
        with f1:
            status_opts = sorted(df["Status"].unique().tolist())
            sel_status = st.multiselect("Filter status", status_opts, placeholder="Semua status")
        with f2:
            q = st.text_input("Cari nama job", placeholder="ketik nama…")
        with f3:
            st.write("")
            st.write("")
            if st.button("🔄 Reset", use_container_width=True):
                st.rerun()
        if sel_status:
            df = df[df["Status"].isin(sel_status)]
        if q:
            df = df[df["Nama Job"].str.contains(q, case=False, na=False)]

        # Pretty dataframe with progress bar
        st.dataframe(
            df,
            use_container_width=True,
            hide_index=True,
            column_config={
                # pct is now 0..100 (not 0..1) — match min/max to actual range
                # so the bar fills correctly. Issue #2: previously bar showed 1-2%
                # fill despite 100% text because value was pct/100 + max_value=1
                # (Streamlit's renderer in 1.49 clamped 0..100 values to the
                # min_value baseline). With max_value=100, a 100% job fills fully.
                "Progress%": st.column_config.ProgressColumn(
                    "Progress", format="%.0f%%", min_value=0, max_value=100
                ),
                "Status": st.column_config.TextColumn("Status", help="Status job"),
                # Include year — without it cross-year sort/UX is ambiguous
                "Dibuat": st.column_config.DatetimeColumn("Dibuat", format="DD MMM YYYY HH:mm"),
            },
            column_order=["ID", "Nama Job", "Status", "Total", "Terkirim", "Gagal", "Progress%", "Dibuat"],
        )
        st.caption(f"Menampilkan {len(df)} job • Progress = Terkirim/Total (bar hijau = on track, oranye = blocked/paused) • klik header untuk sort")

        # Controls — card style
        st.markdown("### 🎮 Kontrol Job")
        with st.container(border=True):
            c_sel, c_act = st.columns([1.4, 2])
            with c_sel:
                # Poin 2: highlight job baru dari Upload → Jobs
                ids = [r["ID"] for r in rows]
                highlight = st.session_state.get("jobs_highlight_id")
                default_idx = ids.index(highlight) if highlight in ids else 0
                # Issue n5: sync widget key BEFORE selectbox so a stale
                # `jobs_sel` from a prior render doesn't shadow the new
                # highlight. Without this, `sel` (selectbox return value)
                # returns the previous pick, breaking the `highlight == sel`
                # caption check below — the "✨ Job baru" caption disappears
                # even though the highlight DID update.
                if highlight in ids and st.session_state.get("jobs_sel") != highlight:
                    st.session_state["jobs_sel"] = highlight
                # Clear highlight after first consumption so the caption
                # only shows once for the new job, not on every visit.
                if highlight in ids and default_idx == ids.index(highlight):
                    # Defer clearing: only clear on the next rerun where the
                    # user hasn't changed selection. We keep highlight set
                    # this turn so the caption shows; subsequent visits
                    # without a fresh highlight won't re-trigger.
                    pass
                sel = st.selectbox("Pilih job untuk aksi", ids, index=default_idx, format_func=lambda x: f"#{x} — {next((r['Nama Job'] for r in rows if r['ID']==x),'')}", key="jobs_sel")
                # Issue n1: mirror the Kontrol selection into selected_job_id
                # so the Job Detail page can pick it up on next nav. Without
                # this, Job Detail reverts to newest.
                if st.session_state.get("selected_job_id") != sel:
                    st.session_state["selected_job_id"] = sel
                if highlight and highlight == sel:
                    st.caption("✨ Job baru yang kamu buat")
                job = JobRepository(session).get_by_id(sel)
                if job:
                    col = status_color(job.status)
                    st.markdown(
                        f'<span style="display:inline-block; padding:4px 12px; border-radius:999px; background:{col}15; color:{col}; font-weight:700; border:1px solid {col}30;">● {job.status}</span> <span style="color:#94A3B8; font-size:13px;">— {job.name}</span>',
                        unsafe_allow_html=True,
                    )
                    st.caption(f"{job.sent_count}/{job.total_recipients} terkirim • {job.failed_count} gagal")
            with c_act:
                st.write("")
                # Disable Resume jika completed/cancelled/completed_with_errors (poin 3)
                # PLUS disable Resume saat off time (kill_switch atau off_hours) — round 2 patch 2026-09-03.
                _job_status = job.status if job else ""
                _resume_disabled = _job_status in (
                    "completed",
                    "completed_with_errors",
                    "cancelled",
                ) or off_time
                _resume_help = None
                if _job_status in ("completed", "completed_with_errors", "cancelled"):
                    _resume_help = "Tidak bisa resume jika sudah completed/cancelled"
                elif off_time and gs["reason"] == "kill_switch":
                    _resume_help = "Kill switch AKTIF — matikan dulu di Settings → Guard."
                elif off_time and gs["reason"] == "off_hours":
                    _resume_help = (
                        f"OFF Time — Resume job akan defer recipients ke `scheduled` sampai "
                        f"{nxt_str} ({tz_label}). Tombol di-disabled sampai window berikutnya "
                        f"agar tidak ada recipient yang langsung terkirim di luar jam kerja."
                    )
                a1, a2, a3, a4 = st.columns(4)
                if a1.button("⏸ Pause", use_container_width=True, disabled=_job_status in ("completed", "completed_with_errors", "cancelled")):
                    _transition(sel, "pause")
                    st.rerun()
                if a2.button(
                    "▶ Resume",
                    type="primary",
                    use_container_width=True,
                    disabled=_resume_disabled,
                    help=_resume_help,
                ):
                    _transition(sel, "resume")
                    st.rerun()
                if a3.button("✖ Cancel", use_container_width=True, disabled=_job_status in ("completed", "completed_with_errors", "cancelled")):
                    _transition(sel, "cancel")
                    st.rerun()
                if a4.button("🔄 Refresh", use_container_width=True):
                    st.rerun()
    finally:
        session.close()


# ── Job Detail ──────────────────────────────────────────────────────────────
def render_job_detail():
    # WA-Bulk Issue #21: the sidebar nav icon (🔍) suggested search, but
    # the page is a detail view. Use 👁 (eye = view) in the page header
    # for clarity. The sidebar icon stays as the source-of-truth in
    # common.py — only the in-page header emoji changes here.
    render_page_header("Job Detail", "Rincian recipient per job — filter, retry, ekspor", "👁")
    settings = get_settings()
    session = _session()
    try:
        from src.config.settings import load_settings
        from src.repositories.repositories import JobRepository, RecipientRepository

        jobs = JobRepository(session).list_jobs(limit=200)
        if not jobs:
            _empty_state(
                "👁",
                "Belum ada job untuk dilihat",
                "Job Detail muncul otomatis setelah ada job di sistem.",
                "Atau buka **Upload & Create Job** untuk buat job baru.",
            )
            return

        # Job picker — nice card
        c_pick, c_info = st.columns([1.1, 1.6])
        with c_pick:
            ids = [j.id for j in jobs]
            # Issue n1+n2+n4: read priority from URL ?job_id=N first (deep-link
            # support), then detail_job_id (set by Upload "Lihat Detail" button),
            # then selected_job_id (set by Jobs page "Kontrol Job" selectbox).
            # Fall back to newest (index 0) when none of those are set or
            # point to a job that no longer exists.
            url_job_id = None
            try:
                qp = st.query_params
                if qp and "job_id" in qp:
                    raw = qp["job_id"]
                    if isinstance(raw, list):
                        raw = raw[0] if raw else None
                    if raw is not None:
                        url_job_id = int(raw)
            except Exception:
                url_job_id = None
            priority_id = (
                url_job_id
                or st.session_state.get("detail_job_id")
                or st.session_state.get("selected_job_id")
            )
            default_idx = ids.index(priority_id) if priority_id in ids else 0
            # Sync the widget key BEFORE the selectbox call so the persisted
            # value doesn't shadow `index=`. Otherwise Streamlit's widget
            # state takes precedence and the user's prior selection sticks.
            if priority_id in ids and st.session_state.get("detail_job_sel") not in ids:
                st.session_state["detail_job_sel"] = priority_id
            # Also reflect URL param in the address bar so reload keeps it.
            if url_job_id and url_job_id in ids:
                try:
                    st.query_params["job_id"] = str(url_job_id)
                except Exception:
                    pass
            job_sel = st.selectbox(
                "Pilih job",
                ids,
                index=default_idx,
                format_func=lambda x: f"#{x} — {next((j.name for j in jobs if j.id==x), '')}",
                key="detail_job_sel",
            )
            # Keep URL param in sync when the user picks a different job from
            # the selectbox — otherwise deep-link breaks on manual navigation.
            try:
                if int(job_sel) != url_job_id:
                    st.query_params["job_id"] = str(int(job_sel))
            except Exception:
                pass
        job = JobRepository(session).get_by_id(job_sel)
        if not job:
            return
        with c_info:
            pct = (job.sent_count / job.total_recipients * 100) if job.total_recipients else 0
            col = status_color(job.status)
            from src.utils.timezone import format_local

            tz2 = settings.app_timezone
            st.markdown(
                f"""
<div style="background:#1E293B; border:1px solid #334155; border-radius:14px; padding:14px 16px; display:flex; justify-content:space-between; align-items:center;">
  <div>
    <div style="font-weight:800; color:#F1F5F9; font-size:15px;">{job.name}</div>
    <div style="color:#94A3B8; font-size:12px;">ID #{job.id} • {format_local(job.created_at, tz2)} • {job.total_recipients} recipient</div>
  </div>
  <div style="text-align:right;">
    <span style="display:inline-block; padding:6px 14px; border-radius:999px; background:{col}15; color:{col}; font-weight:800; border:1px solid {col}30; font-size:12px;">● {job.status.upper()}</span>
    <div style="color:#CBD5E1; font-size:12px; margin-top:6px;">{pct:.0f}% • {job.sent_count} sent • {job.failed_count} failed</div>
  </div>
</div>
                """,
                unsafe_allow_html=True,
            )

        # Filters row
        f1, f2, f3 = st.columns([1.3, 1, 0.7])
        with f1:
            status_filter = st.multiselect(
                "Filter status", [s.value for s in __import__("src.domain.enums", fromlist=["RecipientStatus"]).RecipientStatus], placeholder="Semua status", key="detail_status"
            )
        with f2:
            phone_q = st.text_input("Cari phone", placeholder="62812…", key="detail_phone")
        with f3:
            limit = st.selectbox("Limit", [50, 100, 200, 500], index=1)

        recips = RecipientRepository(session).list_for_job(job.id, status=status_filter or None, phone=phone_q or None, limit=limit)

        if not recips:
            st.info("Tidak ada recipient untuk filter ini.")
            return

        rdf = pd.DataFrame(
            [
                {
                    "ID": r.id,
                    "Phone": r.phone_number,
                    "Pesan": truncate_utf8(r.normalized_message, 42),
                    "Status": r.status,
                    "Try": r.attempt_count,
                    "Kirim Pada": __import__("src.utils.timezone", fromlist=["to_local"]).to_local(r.send_at, settings.app_timezone),
                    "Error": getattr(r, "last_error_category", "") or "",
                    "ErrorDetail": getattr(r, "last_error_message", "") or "",
                }
                for r in recips
            ]
        )
        st.dataframe(
            rdf,
            use_container_width=True,
            hide_index=True,
            height=380,
            column_config={
                "Status": st.column_config.TextColumn("Status"),
                "Kirim Pada": st.column_config.DatetimeColumn("Kirim Pada", format="DD MMM HH:mm"),
                "Error": st.column_config.TextColumn("Error", help="Kategori error — hover untuk detail"),
                "ErrorDetail": st.column_config.TextColumn("Detail Error", help="Pesan error lengkap dari OpenWA", width="large"),
            },
        )
        st.caption(f"{len(recips)} recipient • klik header untuk sort • filter aktif: {', '.join(status_filter) if status_filter else 'semua'}")

        # Retry & export
        with st.container(border=True):
            st.markdown("#### ♻️ Retry & Ekspor")
            c_r1, c_r2, c_r3 = st.columns([1.2, 1, 1])
            failed = [r for r in recips if r.status == "failed"]
            with c_r1:
                if failed:
                    rid = st.selectbox("Recipient failed", [r.id for r in failed], format_func=lambda x: f"#{x} — {next((r.phone_number for r in failed if r.id==x), '')}", key="retry_sel")
                    if st.button("↻ Retry selected", type="primary", use_container_width=True):
                        r = RecipientRepository(session).get_by_id(rid)
                        from src.services.job_service import JobService

                        JobService(session, load_settings()).retry_recipient(r)
                        st.success(f"Recipient #{rid} di-requeue → queued.")
                        st.rerun()
                else:
                    st.success("Tidak ada recipient `failed` — semua lancar ✅")
            with c_r2:
                # Export
                csv = rdf.to_csv(index=False).encode("utf-8")
                st.download_button(
                    "⬇️ Download CSV (filtered)", csv, file_name=f"job_{job.id}_recipients.csv", mime="text/csv", use_container_width=True
                )
            with c_r3:
                if st.button("🔄 Refresh detail", use_container_width=True):
                    st.rerun()

        # Attempt history for selected recipient (optional)
        with st.expander("📜 Lihat attempt history (pilih recipient)"):
            all_ids = [r.id for r in recips]
            hist_id = st.selectbox("Recipient ID", all_ids, key="hist_sel")
            if hist_id:
                from src.repositories.repositories import AttemptRepository

                atts = AttemptRepository(session).list_for_recipient(hist_id)
                if atts:
                    adf = pd.DataFrame(
                        [
                            {
                                "Waktu": __import__("src.utils.timezone", fromlist=["to_local"]).to_local(a.created_at, settings.app_timezone),
                                "Status": a.status,
                                "Error": a.error_category or "-",
                                "ErrorDetail": a.error_message or "-",
                                "Provider ID": a.provider_message_id or "-",
                            }
                            for a in atts
                        ]
                    )
                    st.dataframe(
                        adf,
                        use_container_width=True,
                        hide_index=True,
                        column_config={
                            "Error": st.column_config.TextColumn("Error", help="Kategori error — hover untuk detail"),
                            "ErrorDetail": st.column_config.TextColumn("Detail Error", help="Pesan error lengkap dari OpenWA", width="large"),
                        },
                    )
                else:
                    st.caption("Belum ada attempt.")
    finally:
        session.close()


# ── Scheduler ───────────────────────────────────────────────────────────────
def render_scheduler():
    render_page_header("Scheduler / Queue", "Kesehatan antrian, rate guard, dan worker — live")
    session = _session()
    try:
        from src.config.settings import load_settings
        from src.repositories.repositories import JobRepository, RecipientRepository

        settings = load_settings()

        # Queue counts — metrics cards
        counts = RecipientRepository(session).counts_all()
        if not counts:
            st.markdown(
                """<div style="text-align:center; padding: 22px 18px; background:#1E293B; border:1px dashed #334155; border-radius:14px; color:#94A3B8; margin: 8px 0 14px 0;">
  <div style="font-size:36px; line-height:1; margin-bottom:8px;">📭</div>
  <div style="font-weight:700; color:#F1F5F9; font-size:15px; margin-bottom:4px;">Queue kosong</div>
  <div style="font-size:13px; color:#64748b;">Scheduler standby menunggu job. Buat job di **📤 Upload & Create Job** untuk mulai.</div>
  <div style="font-size:12px; color:#94a3b8; margin-top:8px; font-style:italic;">Worker poll tiap beberapa detik — job `queued`/`scheduled` akan diproses otomatis.</div>
</div>""",
                unsafe_allow_html=True,
            )
        else:
            # Show top 6 most relevant statuses first
            order = ["queued", "scheduled", "sending", "sent", "delivered", "read", "failed", "paused", "unknown", "pending", "invalid", "cancelled"]
            sorted_items = sorted(counts.items(), key=lambda x: order.index(x[0]) if x[0] in order else 99)
            n = min(len(sorted_items), 6)
            cols = st.columns(n)
            for col, (status, cnt) in zip(cols, sorted_items[:n], strict=False):
                col.metric(status.capitalize(), cnt, border=True)
            # remaining as caption
            if len(sorted_items) > 6:
                rest = ", ".join(f"{k}:{v}" for k, v in sorted_items[6:])
                st.caption(f"Lainnya: {rest}")

            # Tiny bar chart
            try:
                # WA-Bulk Issue #6: filter out NaN/None statuses to avoid
                # Vega-Lite "Infinite extent" warnings on the count axis.
                # st.bar_chart wraps Vega-Lite v5; when a row has None for
                # the count column, the aggregate domain becomes undefined.
                chart_items = [
                    {"status": k, "count": v}
                    for k, v in sorted_items
                    if v is not None and v > 0
                ]
                if chart_items:
                    chart_df = pd.DataFrame(chart_items)
                    # green-500, semantik "delivered" — bukan AI-default indigo
                    st.bar_chart(chart_df, x="status", y="count", color="#22c55e", horizontal=False)
                    # Issue #15: show the max value inline as a caption so
                    # users can confirm the Y-axis tick spacing without
                    # squinting at the chart. Vega-Lite's nice-rounding
                    # produces e.g. tick 25 for max 26; the bar is at the
                    # very top but not actually clipped. The caption makes
                    # the relationship explicit.
                    if not chart_df.empty:
                        st.caption(
                            f"📊 Tertinggi: **{int(chart_df['count'].max())}** "
                            f"({chart_df.loc[chart_df['count'].idxmax(), 'status']})"
                        )
                else:
                    st.caption("Belum ada recipient berkirim untuk divisualisasikan.")
            except Exception:
                pass

        # Health row
        c_h1, c_h2, c_h3, c_h4 = st.columns(4)
        with c_h1:
            st.markdown("**Guard**")
            st.caption(f"Min delay {settings.min_delay_seconds}s • Max {settings.max_delay_seconds}s • Batch {settings.batch_size}")
            # kill switch indicator
            try:
                from src.repositories.repositories import ConfigRepository

                cfg = ConfigRepository(session)
                row = cfg.get("kill_switch_enabled")
                ks = row.config_value.lower() in ("true", "1", "yes", "on") if row else False
                if ks:
                    st.error("⛔ Kill-switch AKTIF — tidak ada pengiriman baru")
                else:
                    st.success("✅ Kill-switch OFF")
            except Exception:
                st.caption("Kill-switch —")
        with c_h2:
            st.markdown("**Rate Limit**")
            st.caption(f"{settings.max_messages_per_minute}/min • {settings.max_messages_per_hour}/jam • {settings.max_messages_per_day}/hari")
            # simplistic usage bar (today count vs limit)
            today_cnt = counts.get("sent", 0) + counts.get("delivered", 0) + counts.get("read", 0)
            pct_day = min(today_cnt / max(settings.max_messages_per_day, 1), 1.0)
            st.progress(pct_day, text=f"Hari ini ~{today_cnt} / {settings.max_messages_per_day}")
        with c_h3:
            st.markdown("**Working Hours**")
            wh = "ON" if settings.working_hours_enabled else "OFF (24/7)"
            st.caption(f"{wh} • {settings.working_hours_start}–{settings.working_hours_end} • {settings.working_days}")
            st.caption(f"Poll tiap {settings.scheduler_poll_seconds}s • TZ {settings.app_timezone}")
        with c_h4:
            st.markdown("**OpenWA**")
            st.caption(f"{settings.openwa_base_url}")
            if st.button("🔎 Test OpenWA", use_container_width=True):
                from src.integrations.openwa_client import OpenWAClient

                ok = OpenWAClient(settings).health_check()
                st.success("Healthy ✅") if ok else st.error("Unreachable ❌")
            if st.button("🔄 Refresh monitor", use_container_width=True):
                st.rerun()

        st.divider()
        # Jobs by status — table + json fallback
        st.subheader("Jobs by status")
        jobs = JobRepository(session).list_jobs(limit=200)
        if not jobs:
            st.caption("Belum ada job.")
        else:
            by_status: dict[str, int] = {}
            for j in jobs:
                by_status[j.status] = by_status.get(j.status, 0) + 1
            # Metrics row
            if by_status:
                s_cols = st.columns(min(len(by_status), 5))
                for col, (s, n) in zip(s_cols, sorted(by_status.items()), strict=False):
                    col.metric(s.capitalize(), n)
            # Table
            jdf = pd.DataFrame([{"status": k, "jobs": v} for k, v in by_status.items()])
            st.dataframe(jdf, use_container_width=True, hide_index=True)
            with st.expander("Raw JSON"):
                st.json(by_status)

        # Recent jobs mini table
        if jobs:
            st.markdown("#### 🕒 5 Job terbaru")
            recent = sorted(jobs, key=lambda x: x.created_at or x.id, reverse=True)[:5]
            rdf = pd.DataFrame(
                [{"ID": j.id, "Nama": j.name, "Status": j.status, "Total": j.total_recipients, "Sent": j.sent_count, "Failed": j.failed_count} for j in recent]
            )
            st.dataframe(rdf, use_container_width=True, hide_index=True)

    finally:
        session.close()


def _transition(job_id: int, action: str):
    settings = get_settings()
    session = _session()
    try:
        from src.repositories.repositories import JobRepository
        from src.services.job_service import JobService

        job = JobRepository(session).get_by_id(job_id)
        if not job:
            st.error("Job tidak ditemukan.")
            return
        # Poin 3: completed / cancelled / completed_with_errors tidak bisa resume
        if action == "resume" and job.status in ("completed", "completed_with_errors", "cancelled"):
            st.error(f"Job #{job_id} status `{job.status}` tidak bisa di-resume lagi. Jika error/cancelled karena mati, status akan jadi `completed_with_errors`/`failed` dan bisa retry per-recipient di Job Detail.")
            return
        svc = JobService(session, settings)
        if action == "pause":
            svc.pause_job(job)
        elif action == "resume":
            svc.resume_job(job)
        elif action == "cancel":
            svc.cancel_job(job)
        st.toast(f"Job #{job_id} → {action}", icon="✅")
    except ValueError as exc:
        st.error(str(exc))
    except Exception as exc:
        st.error(f"Gagal {action}: {exc}")
    finally:
        session.close()
