"""Settings page & Audit Log page (E11) — polished with tabs."""
from __future__ import annotations

import pandas as pd
import streamlit as st

from src.ui.common import ensure_db, get_settings, render_page_header


def render_settings():
    render_page_header("Settings", "Guard, working hours, koneksi OpenWA — semua hot-reload dari DB", "🛠️")
    settings = get_settings()
    session = ensure_db()()
    try:
        from src.domain.models import AuditLog as AL
        from src.repositories.repositories import AuditRepository, ConfigRepository

        cfg = ConfigRepository(session)
        audit = AuditRepository(session)

        tab1, tab2, tab3 = st.tabs(["🛡️ Guard & Rate Limit", "🕘 Working Hours", "⛔ Danger Zone"])

        # ── Guard ───────────────────────────────────────────────
        with tab1:
            st.markdown("#### 🛡️ Responsible Sending Guard")
            st.caption("Kontrol operasional — **bukan** bypass proteksi WhatsApp. Delay + rate limit untuk pengiriman terkendali.")
            with st.container(border=True):
                with st.form("guard_form"):
                    # Group 1: Rate Limit
                    st.markdown("**📊 Rate Limit**")
                    g1c1, g1c2, g1c3 = st.columns(3)
                    with g1c1:
                        mn = st.number_input("Max / menit", min_value=1, value=settings.max_messages_per_minute, help="Sliding window 60s")
                    with g1c2:
                        mh = st.number_input("Max / jam", min_value=1, value=settings.max_messages_per_hour, help="Sliding window 3600s")
                    with g1c3:
                        md = st.number_input("Max / hari", min_value=1, value=settings.max_messages_per_day, help="Sliding window 86400s")
                    st.divider()
                    # Group 2: Delay & Batch
                    st.markdown("**⏱️ Delay & Batch**")
                    g2c1, g2c2, g2c3 = st.columns(3)
                    with g2c1:
                        mind = st.number_input("Min delay (detik)", min_value=0, value=settings.min_delay_seconds, help="Jitter uniform min")
                    with g2c2:
                        maxd = st.number_input("Max delay (detik)", min_value=0, value=settings.max_delay_seconds, help="Jitter uniform max")
                    with g2c3:
                        batch = st.number_input("Batch size", min_value=1, value=settings.batch_size, help="Maks per poll cycle")
                    st.divider()
                    # Group 3: Safety
                    st.markdown("**🛟 Safety (auto-cooldown & retry)**")
                    g3c1, g3c2, g3c3 = st.columns(3)
                    with g3c1:
                        cooldown_ct = st.number_input("Cooldown after N fail", min_value=1, value=settings.cooldown_after_consecutive_failures)
                    with g3c2:
                        cooldown_s = st.number_input("Cooldown (detik)", min_value=1, value=settings.cooldown_seconds)
                    with g3c3:
                        maxr = st.number_input("Max retries", min_value=0, value=settings.max_retries, help="Hanya untuk error retryable")

                    st.divider()
                    c_s1, c_s2 = st.columns([1, 1])
                    with c_s1:
                        st.caption("Semua perubahan dicatat di audit log & efektif segera (hot-reload).")
                    with c_s2:
                        submitted = st.form_submit_button("💾 Simpan Guard", type="primary", use_container_width=True)

                if submitted:
                    if mind > maxd:
                        st.error("Min delay tidak boleh > Max delay.")
                    else:
                        for key, val in {
                            "max_messages_per_minute": mn,
                            "max_messages_per_hour": mh,
                            "max_messages_per_day": md,
                            "min_delay_seconds": mind,
                            "max_delay_seconds": maxd,
                            "batch_size": batch,
                            "cooldown_after_consecutive_failures": cooldown_ct,
                            "cooldown_seconds": cooldown_s,
                            "max_retries": maxr,
                        }.items():
                            cfg.set(key, str(val))
                        audit.create(AL(action="update_config", entity_type="config", entity_id="guard", user="owner", changes=str({"guard": "updated"})))
                        session.commit()
                        # update session_state settings for immediate UI reflect
                        try:
                            st.session_state.settings.max_messages_per_minute = mn
                            st.session_state.settings.max_messages_per_hour = mh
                            st.session_state.settings.max_messages_per_day = md
                            st.session_state.settings.min_delay_seconds = mind
                            st.session_state.settings.max_delay_seconds = maxd
                            st.session_state.settings.batch_size = batch
                        except Exception:
                            pass
                        st.success("✅ Guard tersimpan & hot-reload.")
                        st.toast("Guard updated", icon="✅")

            st.info("**Disclaimer:** Guard adalah kontrol operasional internal — tidak menjamin akun bebas pembatasan. Gunakan daftar kontak yang sah & konten sesuai kebijakan WhatsApp.")

        # ── Working Hours ───────────────────────────────────────
        with tab2:
            st.markdown("#### 🕘 Working Hours")
            st.caption("Batasi jam kirim. Jika `enabled=false` → 24/7 (default MVP). Pesan due di luar jam tetap queued sampai window berikutnya.")
            with st.container(border=True):
                col_a, col_b = st.columns([1.1, 1])
                with col_a:
                    wh_enabled = st.checkbox("Aktifkan working hours", value=settings.working_hours_enabled, help="OFF = 24 jam boleh kirim")
                    # Parse HH:MM to time object, default to current settings
                    from datetime import time as _time
                    def _parse_hhmm(s: str, default: _time) -> _time:
                        try:
                            parts = s.strip().split(":")
                            return _time(int(parts[0]), int(parts[1]))
                        except Exception:
                            return default
                    _default_start = _parse_hhmm(settings.working_hours_start, _time(8, 0))
                    _default_end = _parse_hhmm(settings.working_hours_end, _time(17, 0))
                    wh_start_time = st.time_input("Jam mulai", value=_default_start, step=600, help="Waktu mulai window kirim")
                    wh_end_time = st.time_input("Jam selesai", value=_default_end, step=600, help="Waktu akhir window kirim")
                    # Convert back to HH:MM string for storage
                    wh_start = wh_start_time.strftime("%H:%M")
                    wh_end = wh_end_time.strftime("%H:%M")
                    # Day multiselect
                    _all_days = ["mon", "tue", "wed", "thu", "fri", "sat", "sun"]
                    _day_labels = {"mon": "Senin", "tue": "Selasa", "wed": "Rabu", "thu": "Kamis", "fri": "Jumat", "sat": "Sabtu", "sun": "Minggu"}
                    _current_days = [d.strip().lower() for d in settings.working_days.split(",") if d.strip() in _all_days]
                    wh_days_sel = st.multiselect(
                        "Hari aktif",
                        options=_all_days,
                        default=_current_days or _all_days[:5],
                        format_func=lambda d: f"{_day_labels[d]} ({d})",
                        help="Centang hari yang boleh kirim. Default: Senin–Jumat",
                    )
                    wh_days = ",".join(wh_days_sel)
                with col_b:
                    st.markdown("**Preview**")
                    # Simple preview of next working time
                    try:
                        import zoneinfo
                        from datetime import datetime, timezone

                        from src.services.working_hours import (
                            is_within_working_hours,
                            next_working_time,
                        )

                        now_utc = datetime.now(timezone.utc)
                        tz_app = zoneinfo.ZoneInfo(settings.app_timezone)
                        now_local = now_utc.astimezone(tz_app)
                        # Use hot-reloaded DB WH flag so preview reflects Dashboard edits.
                        from src.services.guard import SendingGuard

                        wh_preview = SendingGuard(settings, None).working_hours_enabled
                        # Probe: temporarily flip settings for the in-page call
                        # so is_within_working_hours / next_working_time use
                        # the DB value rather than the env fallback.
                        probe_settings = settings.model_copy(
                            update={"working_hours_enabled": wh_preview}
                        )
                        within = is_within_working_hours(now_utc, probe_settings, enabled=wh_preview)
                        nxt = (
                            next_working_time(now_utc, probe_settings, enabled=wh_preview)
                            if not within
                            else now_utc
                        )
                        nxt_local = nxt.astimezone(tz_app) if nxt.tzinfo else nxt
                        # %Z is empty on Windows for zoneinfo; use %z (offset) + label.
                        tz_label = settings.app_timezone
                        if wh_preview:
                            if within:
                                st.success(
                                    f"Saat ini **dalam** jam kerja ✅ — "
                                    f"{now_local.strftime('%H:%M %z')} ({tz_label})"
                                )
                            else:
                                st.warning(
                                    f"Saat ini **luar** jam kerja ⏸ — next window: "
                                    f"{nxt_local.strftime('%d %b %H:%M %z') if nxt else '—'} "
                                    f"({tz_label})"
                                )
                        else:
                            st.success("Mode 24/7 — selalu dalam jam kerja ✅")
                        st.caption(
                            f"TZ app: {settings.app_timezone} • UTC disimpan di DB • "
                            f"Now local: {now_local.strftime('%d %b %Y %H:%M:%S %z')}"
                        )
                    except Exception as exc:
                        st.caption(f"Preview error: {exc}")

                    if st.button("💾 Simpan Working Hours", type="primary", use_container_width=True):
                        if not wh_days:
                            st.error("Pilih minimal 1 hari aktif.")
                        else:
                            cfg.set("working_hours_enabled", str(wh_enabled).lower())
                            cfg.set("working_hours_start", wh_start)
                            cfg.set("working_hours_end", wh_end)
                            cfg.set("working_days", wh_days)
                            session.commit()
                            try:
                                st.session_state.settings.working_hours_enabled = wh_enabled
                                st.session_state.settings.working_hours_start = wh_start
                                st.session_state.settings.working_hours_end = wh_end
                                st.session_state.settings.working_days = wh_days
                            except Exception:
                                pass
                            st.success("✅ Working hours tersimpan.")
                            st.toast("Working hours updated", icon="✅")

        # ── Danger Zone ───────────────────────────────────────────
        with tab3:
            # Header bahaya yang jelas
            st.markdown(
                """<div style="background:#450A0A; border:1px solid #7F1D1D; border-left:4px solid #EF4444; padding:16px 20px; border-radius:10px; color:#FCA5A5; margin-bottom:16px;">
                <div style="font-size:18px; font-weight:700;">⛔ Danger Zone</div>
                <div style="font-size:12px; opacity:0.9; margin-top:4px;">Aksi di sini <b>berbahaya & tidak bisa dibatalkan</b>. Baca peringatan dengan teliti sebelum klik.</div>
                </div>""",
                unsafe_allow_html=True,
            )
            st.caption("Semua aksi bahaya ada konfirmasi 2 langkah. Jika ragu, jangan klik.")
            st.info("💡 **Koneksi OpenWA** (token/session/webhook) sekarang pindah ke menu **Setup** paling bawah — buka Setup untuk isi kredensial & cek koneksi.")

            c1, c2 = st.columns(2)
            with c1:
                with st.container(border=True):
                    st.markdown("#### 🚨 Kill Switch")
                    st.caption("Hentikan semua pengiriman baru tanpa menghapus data.")
                    try:
                        row = cfg.get("kill_switch_enabled")
                        ks_on = row.config_value.lower() in ("true", "1", "yes", "on") if row else False
                    except Exception:
                        ks_on = False
                    if ks_on:
                        st.markdown("""<div style="background:#450A0A; border:1px solid #7F1D1D; border-left:4px solid #EF4444; padding:12px; border-radius:8px;">
                        <b style="color:#FCA5A5;">⛔ Kill-switch AKTIF</b><br/><span style="color:#FCA5A5; font-size:13px;">Worker tidak akan kirim pesan baru sampai dimatikan.</span></div>""", unsafe_allow_html=True)
                        st.write("")
                        if st.button("🟢 Matikan Kill-switch (resume)", type="primary", use_container_width=True):
                            cfg.set("kill_switch_enabled", "false")
                            session.commit()
                            st.success("Kill-switch dimatikan — worker boleh kirim lagi.")
                            st.rerun()
                    else:
                        st.markdown("""<div style="background:#052E16; border:1px solid #166534; border-left:4px solid #059669; padding:12px; border-radius:8px;">
                        <b style="color:#86EFAC;">✅ Kill-switch OFF</b><br/><span style="color:#86EFAC; font-size:13px;">Pengiriman berjalan normal.</span></div>""", unsafe_allow_html=True)
                        st.write("")
                        with st.expander("🔴 Aktifkan kill-switch?"):
                            st.warning("Ini menghentikan semua attempt baru tanpa menghapus data job. Gunakan saat error beruntun / OpenWA bermasalah.")
                            if st.button("🔴 Aktifkan Kill-switch", type="primary", use_container_width=True):
                                cfg.set("kill_switch_enabled", "true")
                                session.commit()
                                st.error("Kill-switch diaktifkan!")
                                st.rerun()
            with c2:
                with st.container(border=True):

                    st.divider()
                    st.markdown("**🧹 Clear All Jobs**")
                    st.caption("Hapus semua job + recipient + attempt. Job yang masih `queued`/`scheduled`/`sending` akan **tidak terkirim** jika dihapus.")
                    # Issue #17: surface a "test data detected" hint so users
                    # know they can wipe obvious test jobs (`asddsad`, `tsad`,
                    # `tesss`, `tessaww`, `tes`...) before sharing screenshots.
                    try:
                        from src.repositories.repositories import JobRepository
                        _all = JobRepository(session).list_jobs(limit=1000)
                        _test_names = sum(1 for j in _all if any(p in j.name.lower() for p in ("asd", "tsad", "tes", "qwe", "foo", "bar", "test")))
                        if _test_names > 0:
                            st.info(
                                f"ℹ️ Terdeteksi **{_test_names} job dengan nama mirip test** "
                                f"(`asd*`, `tes*`, `tsad`, dll). Gunakan tombol Clear All "
                                f"di bawah untuk hapus sebelum demo/share screenshot."
                            )
                    except Exception:
                        pass
                    # counts for warning
                    try:
                        from src.repositories.repositories import JobRepository
                        q_count = len([j for j in JobRepository(session).list_jobs(limit=1000) if j.status in ("queued", "running", "scheduled", "paused")])
                    except Exception:
                        q_count = 0
                    if q_count > 0:
                        st.warning(f"⚠️ Ada **{q_count} job aktif** / antrian tertunda — jika dihapus, pesan tidak akan terkirim!")
                    # two-step confirmation
                    if "confirm_clear_jobs" not in st.session_state:
                        st.session_state.confirm_clear_jobs = False
                    if not st.session_state.confirm_clear_jobs:
                        if st.button("🗑️ Clear All Jobs", use_container_width=True):
                            st.session_state.confirm_clear_jobs = True
                            st.rerun()
                    else:
                        st.error("Apakah anda **yakin** menghapus SEMUA job? Tindakan tidak bisa dibatalkan.")
                        st.caption("Job yang masih queue akan dibatalkan dan tidak dikirim.")
                        c_yes, c_no = st.columns(2)
                        with c_yes:
                            if st.button("✅ Ya, hapus semua", type="primary", use_container_width=True):
                                try:
                                    from sqlalchemy import text
                                    # delete in FK order
                                    session.execute(text("DELETE FROM send_attempts"))
                                    session.execute(text("DELETE FROM webhook_events"))
                                    session.execute(text("DELETE FROM recipient_messages"))
                                    session.execute(text("DELETE FROM jobs"))
                                    # audit
                                    audit.create(AL(action="clear_all_jobs", entity_type="job", entity_id="*", user="owner", changes="clear all jobs via Settings"))
                                    session.commit()
                                    st.session_state.confirm_clear_jobs = False
                                    st.success("✅ Semua job terhapus.")
                                    st.toast("All jobs cleared", icon="🗑️")
                                    st.rerun()
                                except Exception as exc:
                                    st.error(f"Gagal hapus: {exc}")
                        with c_no:
                            if st.button("❌ Batal", use_container_width=True):
                                st.session_state.confirm_clear_jobs = False
                                st.rerun()

                    st.divider()
                    st.markdown("**Info App**")
                    st.caption(f"Env: `{settings.app_env}` • Log: `{settings.log_level}` • DB: `{settings.database_url}`")
                    st.caption(f"Scheduler poll: {settings.scheduler_poll_seconds}s • Timezone: {settings.app_timezone}")

        # ── Footer kecil ──
        st.markdown(
            """<div style="text-align:center; padding:14px 0 6px 0; color:#94A3B8; font-size:12px; border-top:1px solid #334155; margin-top:18px; font-family:'Inter',sans-serif; letter-spacing:0.01em;">
        Built 4 Life <span style="color:#DC2626;">&#9829;</span> &mdash; From real life needs to real life solutions.
        </div>""",
            unsafe_allow_html=True,
        )
    finally:
        session.close()


def render_audit():
    render_page_header("Logs / Audit", "Jejak perubahan config, job, webhook — untuk debugging & compliance", "📜")
    settings = get_settings()
    session = ensure_db()()
    try:
        from src.domain.models import WebhookEvent
        from src.repositories.repositories import AuditRepository

        # Filters row
        f1, f2, f3 = st.columns([1, 1, 0.7])
        with f1:
            action_filter = st.selectbox("Filter action", ["(semua)", "create_job", "update_config", "pause_job", "resume_job", "cancel_job"], index=0)
        with f2:
            limit = st.selectbox("Limit", [50, 100, 200], index=1)
        with f3:
            if st.button("🔄 Refresh log", use_container_width=True):
                st.rerun()

        audit = AuditRepository(session)
        action = None if action_filter == "(semua)" else action_filter
        logs = audit.list(limit=limit, action=action)
        # WA-Bulk Issue #9: distinguish between "fetched" and "displayed".
        # The previous header said "X entri" but the dataframe height=320
        # could clip rows. We now show fetched count and a clear note that
        # the dataframe is virtualized to its visible window.
        st.markdown(f"#### 📋 Audit Log — {len(logs)} entri diambil (Limit {limit})")
        if logs:
            from src.utils.timezone import to_local

            tz = settings.app_timezone
            df = pd.DataFrame(
                [
                    {
                        "Waktu": to_local(a.created_at, tz),
                        "Aksi": a.action,
                        "Entitas": f"{a.entity_type}#{a.entity_id}" if a.entity_id else a.entity_type,
                        "User": getattr(a, "user", "") or "owner",
                        "Perubahan": (str(a.changes)[:80] + "…") if a.changes and len(str(a.changes)) > 80 else (a.changes or ""),
                    }
                    for a in logs
                ]
            )
            # Removed height=320 so Streamlit doesn't clip rows; the user
            # can sort by clicking the column header. Issue #9 root cause
            # was the height-driven virtualization producing a visible-row
            # count that didn't match the header.
            st.dataframe(
                df,
                use_container_width=True,
                hide_index=True,
                column_config={"Waktu": st.column_config.DatetimeColumn("Waktu", format="DD MMM YYYY HH:mm:ss")},
            )
            csv = df.to_csv(index=False).encode("utf-8")
            st.download_button("⬇️ Download audit CSV", csv, file_name="wa_bulk_audit.csv", mime="text/csv")
        else:
            st.info("Belum ada audit log.")

        st.divider()
        st.markdown("#### 🔗 Webhook Events — 100 terbaru")
        from sqlalchemy import select

        events = list(session.scalars(select(WebhookEvent).order_by(WebhookEvent.received_at.desc()).limit(100)))
        if events:
            from src.utils.timezone import to_local as _to_local2

            tz2 = settings.app_timezone
            edf = pd.DataFrame(
                [
                    {
                        "Waktu": _to_local2(e.received_at, tz2),
                        "Tipe": e.event_type or "—",
                        "Provider ID": (e.provider_message_id[:16] + "…") if e.provider_message_id and len(e.provider_message_id) > 16 else (e.provider_message_id or "—"),
                        "Job": e.job_id or "—",
                        "Processed": "✅" if e.processed else "—",
                    }
                    for e in events
                ]
            )
            st.dataframe(edf, use_container_width=True, hide_index=True, height=300, column_config={"Waktu": st.column_config.DatetimeColumn("Waktu", format="DD MMM HH:mm")})
            # raw payload peek
            with st.expander("Lihat payload mentah (redacted)"):
                sel = st.selectbox("Pilih event", [e.event_id or f"evt-{e.id}" for e in events], key="audit_evt_sel")
                ev = next((e for e in events if (e.event_id or f"evt-{e.id}") == sel), None)
                if ev:
                    st.code(ev.payload or "—", language="json")
        else:
            st.info("Belum ada webhook event — kirim pesan dulu & pastikan webhook server jalan di :8502.")
            st.caption("Test manual: `curl -X POST http://localhost:8502/webhook/openwa -H 'Content-Type: application/json' -d '{\"event_id\":\"test\",\"event_type\":\"message.delivered\",\"provider_message_id\":\"msg_xxx\"}'`")

        # Footer stats
        st.caption(f"DB: `data/wa_bulk.db` • Logs: `logs/app.log` • Poll: {get_settings().scheduler_poll_seconds}s")
    finally:
        session.close()
