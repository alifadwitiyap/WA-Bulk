"""Upload & Create Job page — polished."""
from __future__ import annotations

import streamlit as st

from src.services.parser import parse_file
from src.services.validator import ImportValidator
from src.ui.common import alert_card, ensure_db, get_settings, render_page_header


def render():
    # Issue n3: persistent banner for the most recently created job.
    # Previous implementation rendered the "Lihat di Jobs" / "Lihat Detail"
    # inline buttons only inside the same rerun where the "Buat Job" button
    # returned True. Any subsequent rerun (file remove, focus, lazy
    # re-render) wiped them. We now store the last-created job info in
    # session_state and render a sticky banner with the nav buttons at the
    # top of the page on every subsequent visit. The banner can be
    # dismissed by the user.
    _render_last_created_banner()
    render_page_header("Upload & Create Job", "Upload Excel/CSV → validasi → preview → Create Job", "📤")
    settings = get_settings()

    # Layout: left uploader, right help + template
    left, right = st.columns([1.5, 1])
    with left:
        st.markdown("#### 📂 Upload File")
        uploaded = st.file_uploader(
            "Pilih file Excel (.xlsx) atau CSV (.csv)",
            type=["xlsx", "csv"],
            help="Kolom wajib: phone_number, message. Opsional: send_at, name, external_id",
        )
        job_name = st.text_input("Nama job", placeholder="mis. Promo 30 Aug — ad hoc", help="Nama untuk identifikasi di Jobs. Wajib diisi.")
        # Template download — mime harus text/csv, key unik biar Streamlit 1.62 ga clash
        st.caption("Butuh template?")
        tmpl_csv = (
            b"phone_number,message,send_at,name\n"
            b'628123456789,"Halo Budi! Ini pesan bulk via WA-Bulk.",2026-08-30 19:00,Budi\n'
            b'081234567890,"Halo Sari! Pesan ad hoc - langsung kirim.",,Sari\n'
            b'628987654321,"Selamat ulang tahun {name}! Semoga sehat selalu.",2026-08-31 09:00,Andi\n'
        )
        st.download_button(
            "⬇️ Download template CSV",
            data=tmpl_csv,
            file_name="wa_bulk_template.csv",
            mime="text/csv",
            key="download_template_csv",
            use_container_width=True,
        )
        with st.expander("📄 Lihat isi template (copy manual jika download bermasalah)"):
            st.code(
                "phone_number,message,send_at,name\n"
                '628123456789,"Halo Budi! Ini pesan bulk via WA-Bulk.",2026-08-30 19:00,Budi\n'
                '081234567890,"Halo Sari! Pesan ad hoc - langsung kirim.",,Sari\n',
                language="csv",
            )
    with right:
        with st.container(border=True):
            st.markdown("**📋 Format Kolom**")
            st.markdown(
                """
- `phone_number` **wajib** — `0812...`, `+62812...`, atau `62812...` → dinormalisasi ke `62...`
- `message` **wajib** — isi pesan (tidak boleh kosong)
- `send_at` opsional — kosong = ad hoc (kirim segera). Isi = `2026-08-30 19:00` atau `2026-08-30T19:00:00`
- `name`, `external_id` opsional — untuk personalisasi & tracking
"""
            )
            st.info("**Tips:** `send_at` gagal parse → baris jadi invalid (tidak auto-kirim). Cek preview sebelum Create Job.")

    if uploaded is None:
        st.markdown("---")
        empty_state_html = (
            '<div class="wa-empty">'
            '<div class="wa-empty-icon">📤</div>'
            '<div class="wa-empty-title">Drop file di atas untuk mulai</div>'
            '<div class="wa-empty-hint">.xlsx / .csv • maks ~5k baris per upload (konservatif)</div>'
            '</div>'
        )
        st.markdown(empty_state_html, unsafe_allow_html=True)
        return

    # WA-Bulk Issue #19: highlight incomplete required fields inline so
    # the user can see the causal link. The previous layout stacked the
    # warnings below the form, with no visual link to the input that
    # needed attention. We now render a red-tinted "missing" pill next
    # to the relevant field.
    _name_missing = not job_name.strip()

    content = uploaded.getvalue()
    try:
        parsed = parse_file(uploaded.name, content)
    except ValueError as exc:
        # Issue #11: friendly error mapping happens in parser; we just
        # show the (already friendly) message and bail.
        st.error(f"❌ Gagal memproses file: {exc}")
        return

    # WA-Bulk Issue #10: validate required columns BEFORE the success
    # banner. The previous order showed "File terbaca ✅" first, then
    # later revealed that no row was valid (because the columns were
    # missing). That was misleading. Now we surface the column-missing
    # error here as an explicit error, with the headers we DID see, so
    # the user knows exactly what's wrong.
    required = ("phone_number", "message")
    headers_lower = {h.lower() for h in parsed.headers}
    missing = [c for c in required if c not in headers_lower]
    if missing or parsed.row_count == 0:
        headers_hint = (
            f"Header terdeteksi: `{', '.join(parsed.headers) if parsed.headers else '(kosong)'}`"
            if parsed.headers
            else "File tidak punya header baris pertama."
        )
        st.error(
            f"❌ File **{uploaded.name}** tidak punya kolom wajib.\n\n"
            f"- Kolom yang hilang: **{', '.join(missing) if missing else '(tidak ada baris data)'}**\n"
            f"- {headers_hint}\n\n"
            f"Kolom wajib: `phone_number`, `message`. Opsional: `send_at`, `name`, `external_id`.\n"
            f"Unduh template di bawah sebagai acuan."
        )
        return

    st.success(f"File terbaca: **{uploaded.name}** — {parsed.row_count} baris • Headers: `{', '.join(parsed.headers)}`")

    validator = ImportValidator(settings)
    summary = validator.validate(parsed)

    _render_summary(summary)

    # Confirmation area — card
    st.markdown("---")
    with st.container(border=True):
        st.markdown("#### ✅ Konfirmasi")
        # WA-Bulk Issue #19: show inline warning for missing Nama Job
        # directly above the relevant input column, with a red tint that
        # makes the causal link obvious.
        if _name_missing:
            st.markdown(
                alert_card("danger", "⚠️ Nama job belum diisi — isi di kolom kiri sebelum klik Buat Job."),
                unsafe_allow_html=True,
            )
        col_c1, col_c2 = st.columns([1.2, 1])
        with col_c1:
            st.caption(f"Valid **{summary.valid_count}** • Invalid **{summary.invalid_count}** • Ad hoc **{summary.ad_hoc_count}** • Scheduled **{summary.scheduled_count}**")
            agree = st.checkbox("Saya sudah cek preview & siap buat job", value=False)
            if _name_missing:
                st.caption("👆 Lihat peringatan merah di atas.")
            if summary.valid_count == 0:
                st.error("Tidak ada baris valid — perbaiki file & upload ulang.")
        with col_c2:
            disabled = (summary.valid_count == 0) or _name_missing or (not agree)
            if st.button("✔ Buat Job / Mulai Kirim", type="primary", disabled=disabled, use_container_width=True, help="Buat job di DB — ad hoc langsung queued, scheduled jadi draft"):
                _create_job(job_name.strip(), summary)
            if not agree:
                st.caption("Centang checkbox dulu untuk enable tombol.")
            else:
                st.caption("Tombol aktif — klik untuk buat job.")


def _render_summary(summary):
    from src.ui.common import get_settings

    settings = get_settings()
    # Metrics row — 5 cards
    c1, c2, c3, c4, c5 = st.columns(5)
    c1.metric("Total", summary.total_rows, border=True)
    c2.metric("Valid", summary.valid_count, border=True)
    c3.metric("Invalid", summary.invalid_count, delta_color="inverse", border=True)
    c4.metric("Ad hoc", summary.ad_hoc_count, help="send_at kosong → queued", border=True)
    c5.metric("Scheduled", summary.scheduled_count, help="send_at terisi → draft/scheduled", border=True)

    # Progress bar for valid ratio
    if summary.total_rows:
        pct = summary.valid_count / summary.total_rows
        st.progress(pct, text=f"Valid {summary.valid_count}/{summary.total_rows} ({pct:.0%})")
        if summary.invalid_count > 0:
            st.caption(f"⚠️ {summary.invalid_count} baris invalid tidak akan masuk antrian — lihat detail di bawah.")

    # Schedule summary pill
    if summary.scheduled_count > 0 and summary.ad_hoc_count > 0:
        st.info(f"Campuran: **{summary.ad_hoc_count} ad hoc** akan queued segera, **{summary.scheduled_count} scheduled** menunggu `send_at`.")
    elif summary.scheduled_count > 0:
        st.info("Semua **scheduled** — job akan status `draft`, scheduler kirim pas `send_at` tiba (TZ Asia/Jakarta).")
    elif summary.valid_count > 0:
        st.success("Semua **ad hoc** — job akan `queued` → worker langsung proses.")

    if summary.sample_rows:
        st.markdown("#### 👀 Preview (maks 20 baris normalisasi)")
        import pandas as pd

        from src.utils.timezone import to_local

        tz = settings.app_timezone
        df = pd.DataFrame(
            [
                {
                    "Phone": r.phone_number,
                    "Pesan": (r.message[:52] + "…") if len(r.message) > 52 else r.message,
                    "Kirim Pada": to_local(r.send_at, tz).strftime("%d %b %H:%M") if r.send_at else "— ad hoc",
                    "Nama": r.name or "—",
                }
                for r in summary.sample_rows
            ]
        )
        st.dataframe(df, use_container_width=True, hide_index=True, height=320)
        st.caption(f"Pratinjau 20 baris pertama setelah normalisasi (phone → `62...`, send_at → {tz}).")

    if summary.warnings:
        with st.expander(f"⚠️ Peringatan ({len(summary.warnings)}) — baris tetap valid", expanded=len(summary.warnings) <= 5):
            import pandas as pd

            wdf = pd.DataFrame([{"Baris": w.row_index + 2, "Catatan": w.reason} for w in summary.warnings])
            st.dataframe(wdf, use_container_width=True, hide_index=True, height=min(260, 44 + len(wdf) * 35))
            st.caption("Peringatan tidak memblokir baris ini — tetap akan dikirim. Cek apakah memang disengaja.")

    if summary.errors:
        with st.expander(f"⚠️ Error validasi ({len(summary.errors)}) — klik untuk detail", expanded=len(summary.errors) <= 5):
            import pandas as pd

            edf = pd.DataFrame([{"Baris": e.row_index + 2, "Alasan": e.reason} for e in summary.errors])
            st.dataframe(edf, use_container_width=True, hide_index=True, height=min(260, 44 + len(edf) * 35))
            csv = edf.to_csv(index=False).encode("utf-8")
            st.download_button("⬇️ Download error report CSV", csv, file_name="wa_bulk_errors.csv", mime="text/csv")
            st.caption("Baris = nomor di Excel/CSV (header = baris 1). Perbaiki & upload ulang.")


def _create_job(name: str, summary):
    from src.repositories.database import init_db
    from src.services.job_service import JobService

    settings = get_settings()
    init_db(settings)
    session_factory = ensure_db()
    session = session_factory()
    try:
        job_uuid = getattr(summary, "_job_uuid", None)
        job = JobService(session, settings).create_job(name, summary, job_uuid=job_uuid)
        session.commit()
        # Issue n3: stash the new job in session_state so a persistent banner
        # (rendered at the top of the page on every rerun) can show nav
        # buttons even after the success message scrolls out of view.
        st.session_state["last_job_id"] = job.id
        st.session_state["last_created_job"] = {
            "id": job.id,
            "name": job.name,
            "status": job.status,
            "recipients": job.total_recipients,
        }
        st.balloons()
        # Inline quick-action buttons still rendered here so the user can
        # click immediately. The persistent banner above also carries the
        # same nav buttons for after-the-fact navigation.
        c1, c2 = st.columns(2)
        with c1:
            if st.button("📋 Lihat di Jobs", type="primary", use_container_width=True, key="goto_jobs"):
                _nav_to_job("Jobs", job.id, highlight=True)
        with c2:
            if st.button("🔍 Lihat Detail", use_container_width=True, key="goto_detail"):
                _nav_to_job("Job Detail", job.id, highlight=False)
        st.success(
            f"✅ Job dibuat: **#{job.id} — {job.name}** • status `{job.status}` • "
            f"{job.total_recipients} recipient. Banner di atas tetap ada sampai "
            f"kamu navigasi atau dismiss."
        )
        st.info(
            f"Job ID `{job.id}` — cek di halaman **Jobs** atau **Job Detail**. "
            f"Ad hoc akan diproses worker dalam ~{settings.scheduler_poll_seconds}s."
        )
    except Exception as exc:
        st.error(f"Gagal buat job: {exc}")
    finally:
        session.close()


def _nav_to_job(page: str, job_id: int, highlight: bool = False) -> None:
    """Centralized nav helper: set page + sync selection keys + rerun.

    Issue n1+n2+n3: all nav paths (sidebar, inline button, persistent
    banner) MUST go through this so the receiving page can read the
    right job from `detail_job_id` / `selected_job_id` / `jobs_highlight_id`.
    """
    st.session_state.nav_page = page
    st.session_state["nav_page"] = page
    st.session_state["selected_job_id"] = job_id
    if highlight:
        st.session_state["jobs_highlight_id"] = job_id
    if page == "Job Detail":
        st.session_state["detail_job_id"] = job_id
    st.rerun()


def _render_last_created_banner() -> None:
    """Sticky banner with nav buttons for the most recently created job.

    Reads `st.session_state["last_created_job"]` (set by `_create_job`).
    Persists across reruns until the user clicks Dismiss, navigates away,
    or starts a new upload. Independent of Streamlit's ephemeral widget
    state so it survives file-uploader interactions, focus changes, etc.
    """
    job_info = st.session_state.get("last_created_job")
    if not job_info:
        return
    job_id = job_info.get("id")
    job_name = job_info.get("name", "")
    job_status = job_info.get("status", "")
    recips = job_info.get("recipients", 0)
    banner_html = (
        f'<div class="wa-alert-card wa-alert-success" style="margin-bottom:12px; '
        f'display:flex; align-items:center; justify-content:space-between; gap:12px;">'
        f'<div><div style="font-size:15px; font-weight:700;">✅ Job #{job_id} — {job_name}</div>'
        f'<div style="font-size:12px; opacity:0.9; margin-top:2px;">status: {job_status} • {recips} recipient</div></div>'
        f'<div style="font-size:11px; opacity:0.85;">Pintasan cepat:</div>'
        f'</div>'
    )
    st.markdown(banner_html, unsafe_allow_html=True)
    c1, c2, c3 = st.columns([1, 1, 0.5])
    with c1:
        if st.button(
            f"📋 Lihat #{job_id} di Jobs",
            type="primary",
            use_container_width=True,
            key=f"banner_goto_jobs_{job_id}",
        ):
            _nav_to_job("Jobs", job_id, highlight=True)
    with c2:
        if st.button(
            f"👁 Lihat #{job_id} Detail",
            use_container_width=True,
            key=f"banner_goto_detail_{job_id}",
        ):
            _nav_to_job("Job Detail", job_id, highlight=False)
    with c3:
        if st.button(
            "✖ Dismiss",
            use_container_width=True,
            key=f"banner_dismiss_{job_id}",
            help="Sembunyikan banner job ini (job tetap ada di Jobs/Detail).",
        ):
            st.session_state["last_created_job"] = None
            st.session_state["jobs_highlight_id"] = None
            st.rerun()
