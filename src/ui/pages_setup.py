"""Setup page — navigasi paling bawah, tombol cek 1-klik (token+webhook+session), tutorial non-IT tanpa curl."""
from __future__ import annotations

import streamlit as st

from src.ui.common import ensure_db, get_settings, render_page_header


def _check_all(eff) -> list[tuple[str, bool, str]]:
    """Cek keseluruhan: token, session, koneksi OpenWA, webhook. Return list (label, ok, detail)."""
    from src.integrations.openwa_client import OpenWAClient

    results: list[tuple[str, bool, str]] = []

    # 1. Token
    tok = (eff.openwa_api_token or "").strip()
    if not tok or tok == "change_me" or len(tok) < 10:
        results.append(("API Token", False, "Token kosong / masih 'change_me'. Isi token yang benar di form kiri."))
    else:
        results.append(("API Token", True, f"Terisi ({tok[:8]}...{tok[-4:]})"))

    # 2. Session ID
    sess = (eff.openwa_session_id or "").strip()
    if not sess or len(sess) < 8:
        results.append(("Session ID", False, "Session ID kosong. Isi dari Dashboard OpenWA → Sessions."))
    else:
        results.append(("Session ID", True, f"{sess[:8]}..."))

    # 3. Koneksi OpenWA + status session (ready/disconnected)
    client = OpenWAClient(eff)
    try:
        ok = client.health_check()
        if ok:
            # coba ambil status session untuk detail
            try:
                info = client.session_status()
                st_name = (info or {}).get("status", "ready") if info else "ready"
                phone = (info or {}).get("phone", "-") if info else "-"
                results.append(("Koneksi OpenWA", True, f"Terhubung ✅ — session '{st_name}' | WA: {phone}"))
            except Exception:
                results.append(("Koneksi OpenWA", True, "Terhubung ✅ — siap kirim"))
        else:
            # bedakan: server mati vs session disconnected
            try:
                info = client.session_status()
                if info and info.get("status") == "disconnected":
                    results.append(("Koneksi OpenWA", False, "Server nyala tapi WhatsApp belum terhubung (disconnected). Buka http://localhost:2785 → scan QR / klik Start."))
                elif info:
                    results.append(("Koneksi OpenWA", False, f"Status: {info.get('status','unknown')} — buka http://localhost:2785 untuk cek."))
                else:
                    results.append(("Koneksi OpenWA", False, "Tidak bisa terhubung. Pastikan Docker OpenWA jalan (docker ps harus ada openwa-api). Lalu buka http://localhost:2785"))
            except Exception as exc2:
                results.append(("Koneksi OpenWA", False, f"Tidak terhubung: {exc2}. Pastikan Docker jalan & buka http://localhost:2785"))
    except Exception as exc:
        results.append(("Koneksi OpenWA", False, f"Error cek koneksi: {exc}"))

    # 4. Webhook (opsional tapi penting untuk status delivered/read)
    try:
        whs = client.list_webhooks()  # type: ignore[attr-defined]
        # OpenWA balikin list dengan field `active` — hanya yang active=True yang dihitung nyala
        active_whs = [w for w in (whs or []) if w.get("active")]
        if active_whs:
            urls = ", ".join([w.get("url", "") for w in active_whs[:2]])
            results.append(("Webhook", True, f"Aktif ✅ — {len(active_whs)} terdaftar: {urls[:80]}"))
        elif whs and len(whs) > 0:
            # ada webhook tapi semua nonaktif
            results.append(("Webhook", False, "Nonaktif ⚠️ — webhook ada tapi dimatikan (active=false). Pesan tetap terkirim tapi status 'delivered/read' tidak update. Aktifkan lagi di OpenWA Dashboard → Webhooks → toggle Active ON."))
        else:
            # tidak ada webhook sama sekali — soft warning, tetap True biar tidak block kirim, tapi jelasin
            results.append(("Webhook", False, "Mati ⚠️ — tidak ada webhook terdaftar. Pesan tetap terkirim, tapi status 'delivered/read' tidak update otomatis. Daftar di OpenWA Dashboard → Webhooks (opsional)."))
    except Exception as exc:
        results.append(("Webhook", False, f"Tidak bisa cek webhook: {exc}. Buka http://localhost:2785 → Webhooks untuk cek manual."))

    return results


def render():
    render_page_header("Setup", "Isi kredensial sekali — lalu klik 1 tombol untuk cek semua", "🧭")
    settings = get_settings()
    SessionFactory = ensure_db()
    session = SessionFactory()
    try:
        from src.config.db_settings import load_effective_settings
        from src.domain.models import AuditLog as AL
        from src.repositories.repositories import AuditRepository, ConfigRepository

        cfg = ConfigRepository(session)
        audit = AuditRepository(session)

        try:
            eff = load_effective_settings(session)
            cur_token = eff.openwa_api_token
            cur_sess = eff.openwa_session_id
            cur_url = eff.openwa_base_url
        except Exception:
            eff = settings
            cur_token, cur_sess, cur_url = settings.openwa_api_token, settings.openwa_session_id, settings.openwa_base_url

        def _mask(v: str) -> str:
            if not v or v == "change_me":
                return "change_me"
            return v[:8] + "..." + v[-4:] if len(v) > 12 else "••••••••"

        # Ringkasan atas
        c1, c2, c3 = st.columns(3)
        with c1:
            st.metric("OpenWA URL", cur_url, border=True)
        with c2:
            st.metric("Token", _mask(cur_token), border=True)
        with c3:
            short = (cur_sess[:8] + "...") if cur_sess and len(cur_sess) > 8 else (cur_sess or "-")
            st.metric("Session", short, border=True)

        # Live setup progress — tells user what's done BEFORE they click "Cek Koneksi"
        _has_token = bool(cur_token and cur_token != "change_me" and len(cur_token) >= 10)
        _has_sess = bool(cur_sess and len(cur_sess) >= 8)
        _has_url = bool(cur_url and cur_url != "change_me")
        _done = sum([_has_token, _has_sess, _has_url])
        if _done == 3:
            st.success(f"✅ Setup dasar lengkap ({_done}/3) — klik **Cek Koneksi Lengkap** di bawah untuk verifikasi OpenWA.", icon="✅")
        elif _done > 0:
            st.info(f"📝 Setup dasar: **{_done}/3** terisi — lengkapi sisanya lalu klik **Cek Koneksi Lengkap**.", icon="📝")
        else:
            st.warning("⚠️ Belum ada kredensial — isi form di bawah atau lihat tutorial di panel kanan.", icon="⚠️")
        st.divider()
        left, right = st.columns([1.25, 1])

        with left:
            with st.container(border=True):
                st.markdown("#### 🔑 Kredensial OpenWA")
                st.caption("Isi di sini — otomatis tersimpan dan langsung dipakai. Tidak perlu edit file .env manual.")
                with st.form("setup_openwa_form"):
                    inp_url = st.text_input("Alamat OpenWA", value=cur_url, help="Biarkan default jika pakai Docker. Ganti hanya jika OpenWA di komputer lain.")
                    inp_token = st.text_input("API Token", value="", placeholder=_mask(cur_token), type="password", help="Lihat Tutorial di kanan → Langkah 3")
                    inp_sess = st.text_input("Session ID", value=cur_sess, placeholder="contoh: ***REDACTED-...", help="Lihat Tutorial di kanan → Langkah 4")
                    inp_secret = st.text_input("Webhook Secret (opsional, kosongkan saja jika bingung)", value="", placeholder="kosongkan = tidak pakai", type="password")
                    # Issue #14: full-width submit so the button matches the
                    # input fields above. Without use_container_width the
                    # button rendered narrower than the inputs.
                    submitted = st.form_submit_button("💾 Simpan Kredensial", type="primary", use_container_width=True)

                if submitted:
                    changed = []
                    if inp_token.strip():
                        if len(inp_token.strip()) < 10:
                            st.error("Token terlalu pendek. Copy ulang token yang benar (biasanya panjang, diawali owa_k1_...).")
                        else:
                            cfg.set("openwa_api_token", inp_token.strip(), is_secret=True)
                            st.session_state.settings.openwa_api_token = inp_token.strip()
                            changed.append("token")
                    if inp_sess.strip():
                        cfg.set("openwa_session_id", inp_sess.strip())
                        st.session_state.settings.openwa_session_id = inp_sess.strip()
                        changed.append("session")
                    if inp_url.strip():
                        cfg.set("openwa_base_url", inp_url.strip())
                        st.session_state.settings.openwa_base_url = inp_url.strip()
                        changed.append("alamat")
                    if inp_secret.strip():
                        cfg.set("webhook_secret", inp_secret.strip(), is_secret=True)
                        st.session_state.settings.webhook_secret = inp_secret.strip()
                        changed.append("webhook secret")
                    if changed:
                        audit.create(AL(action="update_config", entity_type="config", entity_id="setup", user="owner", changes=f"setup: {','.join(changed)}"))
                        session.commit()
                        # refresh eff
                        try:
                            eff = load_effective_settings(session)
                        except Exception:
                            pass
                        st.success(f"✅ Tersimpan: {', '.join(changed)}. Sekarang klik tombol 'Cek Koneksi Lengkap' di bawah untuk memastikan semua beres.")
                        st.balloons()
                    else:
                        st.info("Tidak ada yang diubah — isi kolom yang mau diganti lalu klik Simpan.")

            # SATU TOMBOL CEK KESELURUHAN
            st.markdown("###")
            with st.container(border=True):
                st.markdown("#### 🔍 Cek Koneksi Lengkap")
                st.caption("Satu klik cek semua: token, session, koneksi OpenWA, dan webhook.")
                if st.button("🔍 Cek Koneksi Lengkap", type="primary", use_container_width=True, key="setup_check_all"):
                    with st.spinner("Mengecek..."):
                        # reload eff terbaru
                        try:
                            eff2 = load_effective_settings(session)
                        except Exception:
                            eff2 = st.session_state.settings
                        results = _check_all(eff2)
                    # tampilkan hasil — rich cards with status dot + label + detail
                    all_ok = all(ok for _, ok, _ in results)
                    for label, ok, detail in results:
                        _dot = "#22c55e" if ok else "#ef4444"
                        _bg = "#f0fdf4" if ok else "#fef2f2"
                        _border = "#bbf7d0" if ok else "#fecaca"
                        _title_color = "#166534" if ok else "#991b1b"
                        _icon = "✅" if ok else "❌"
                        st.markdown(
                            f"""<div style="display:flex; align-items:flex-start; gap:12px; padding:12px 14px; background:{_bg}; border:1px solid {_border}; border-left:5px solid {_dot}; border-radius:10px; margin-bottom:8px;">
  <div style="font-size:20px; line-height:1;">{_icon}</div>
  <div style="flex:1;">
    <div style="font-weight:700; color:{_title_color}; font-size:14px; margin-bottom:2px;">{label}</div>
    <div style="color:#475569; font-size:13px; line-height:1.5;">{detail}</div>
  </div>
</div>""",
                            unsafe_allow_html=True,
                        )
                    st.divider()
                    if all_ok:
                        st.success("🎉 Semua beres! Kamu sudah bisa kirim WA. Buka menu Upload & Create Job untuk mulai.")
                    else:
                        st.warning("Ada yang perlu dibetulkan — ikuti tulisan merah di atas. Jika bingung, lihat Tutorial di kanan ya.")
                        # hint cepat tanpa curl
                        st.info("💡 Paling sering: Session 'disconnected' → buka **http://localhost:2785** di browser → klik **Start** atau scan QR WhatsApp. Lalu klik Cek lagi.")

                if st.button("🔄 Muat Ulang Halaman", use_container_width=True):
                    st.rerun()

        with right:
            with st.container(border=True):
                st.markdown("#### 📖 Tutorial Lengkap (untuk pemula)")
                st.caption("Ikuti langkah 1–5 berurutan. Tidak perlu buka terminal atau ketik perintah aneh.")
                with st.expander("Langkah 1 & 2 — Pastikan aplikasi jalan & buka OpenWA", expanded=True):
                    st.markdown("""
1. **Pastikan Docker sudah jalan**
   - Di Windows, cari **Docker Desktop** di Start Menu → buka → tunggu sampai tulisannya **Running** (ikon paus hijau).
   - Jika baru install WA-Bulk: double-klik **`scripts\\up.ps1`** (klik kanan → Run with PowerShell). Tunggu sampai selesai.

2. **Buka Dashboard OpenWA**
   - Buka browser (Chrome/Edge) → ketik **`http://localhost:2785`** → Enter.
   - Jika diminta login, pakai akun yang kamu buat saat install OpenWA.
   - Jika ada **QR Code**, scan pakai WhatsApp di HP kamu: **WhatsApp → Settings → Linked Devices → Link a Device → scan QR**.
   - Jika sudah pernah scan, kamu akan langsung lihat daftar **Sessions**.
""")
                with st.expander("Langkah 3 — Copy API Token (tanpa curl)", expanded=False):
                    st.markdown("""
**Cara paling mudah (tanpa perintah):**

**A. Lewat file di komputer:**
1. Buka **File Explorer** → masuk ke folder **`WA-Bulk/OpenWA/data`**
2. Cari file bernama **`.api-key`** (jika tidak terlihat, aktifkan **View → Show → Hidden items**)
3. Klik kanan → **Open with Notepad** → copy semua isinya (biasanya diawali `owa_k1_...`)
4. Paste di form kiri kolom **API Token** → **Simpan**

**B. Lewat Dashboard OpenWA (jika ada menu Settings):**
1. Di **http://localhost:2785** → cari menu **Settings** atau **API Keys**
2. Klik **Copy** pada API Key → paste di WA-Bulk

> Tanda token benar: panjang, diawali `owa_k1_`, tidak sama dengan `change_me`.
""")
                with st.expander("Langkah 4 — Copy Session ID", expanded=False):
                    st.markdown("""
1. Di **http://localhost:2785** → klik menu **Sessions**
2. Kamu akan lihat session bernama **`wa-blast-test`** (atau nama lain)
3. **Klik session tersebut** → lihat di address bar browser, ada ID panjang seperti `***REDACTED-ca19-4e4f-...`
4. Copy ID itu → paste di WA-Bulk kolom **Session ID** → **Simpan**

> Jika tidak ada session: klik **Create Session** → beri nama → **Create** → copy ID-nya.
""")
                with st.expander("Langkah 5 — Simpan & Cek (satu tombol)", expanded=True):
                    st.markdown("""
1. Di WA-Bulk menu **Setup** (paling bawah sidebar) → isi **API Token** + **Session ID** → klik **💾 Simpan Kredensial**
2. Lalu klik **🔍 Cek Koneksi Lengkap** (tombol hijau di bawah form)
3. Tunggu 3–5 detik → lihat hasil:
   - Semua **✅ hijau** → beres, bisa kirim! Buka **Upload & Create Job**.
   - Ada **❌ merah** → baca tulisan di bawahnya, betulkan sesuai petunjuk, lalu klik Cek lagi.

**Jika OpenWA tulis 'disconnected':**
- Buka **http://localhost:2785** → cari session kamu → klik **Start** ▶️ atau scan ulang QR → lalu **Cek Koneksi Lengkap** lagi di WA-Bulk.

**Jika masih bingung:** klik **Muat Ulang Halaman** atau restart Docker: tutup & buka lagi Docker Desktop.
""")
                st.info("🔗 Pintasan: [Buka OpenWA](http://localhost:2785) • [Buka WA-Bulk](http://localhost:8501)")
                st.caption("Butuh bantuan? Screenshot hasil 'Cek Koneksi Lengkap' yang ❌ lalu kirim ke yang bantu install.")

        st.divider()
        st.caption("Kredensial disimpan aman di database (token disamarkan). Jika kamu push WA-Bulk ke Docker Hub, orang lain tinggal `pull` lalu isi kredensial di menu Setup ini — tanpa edit file manual.")

    finally:
        session.close()
