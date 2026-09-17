   # Project.md — WA-Bulk

   ## 1. Identitas Proyek

   | Field | Nilai |
   |---|---|
   | Nama proyek | WA-Bulk |
   | Tujuan | Aplikasi personal untuk mengirim WhatsApp bulk secara ad hoc dan terjadwal, dengan dashboard monitoring dan mekanisme pengiriman yang bertanggung jawab. |
   | Pengguna | Satu pengguna internal: pemilik aplikasi. |
   | Lokasi kode wajib | `D:\project\WA-Bulk` |
   | Bahasa utama | Python |
   | Web framework | Streamlit |
   | WhatsApp integration | `rmyndharis/OpenWA` melalui container yang dijalankan pengguna |
   | Dokumentasi knowledge | Obsidian Hermes Knowledge, mengikuti format OKF |

   ---

   ## 2. Masalah yang Diselesaikan

   Pengguna perlu mengirim pesan WhatsApp kepada banyak kontak secara:

   1. **Ad hoc**, misalnya pengumuman atau pesan tertentu yang perlu dikirim segera.
   2. **Terjadwal**, khususnya pesan ulang tahun berdasarkan tanggal kirim pada data Excel.
   3. **Terkontrol dan terpantau**, sehingga pengguna dapat mengetahui apakah setiap pesan sudah berhasil dikirim, gagal, tertunda, atau perlu dikirim ulang.

   Aplikasi ini merupakan alat personal, bukan platform SaaS, bukan layanan publik, dan bukan sistem multi-user.

   ---

   ## 3. Tujuan Produk

   Aplikasi harus memungkinkan pengguna untuk:

   - Mengunggah file Excel/CSV berisi nomor telepon, isi pesan, dan tanggal/jam kirim.
   - Mengirim bulk message segera bila tanggal/jam kirim kosong.
   - Menjadwalkan pesan bila tanggal/jam kirim diisi.
   - Memantau status pengiriman secara real-time atau near-real-time melalui Streamlit dashboard.
   - Menerima event/status delivery dari webhook OpenWA.
   - Mengatur konfigurasi operational seperti jam aktif, ukuran batch, interval antar pesan, retry, dan endpoint webhook.
   - Memulihkan pekerjaan scheduler setelah komputer/container aktif kembali; pesan yang belum terkirim harus dievaluasi dan dijadwalkan ulang secara aman.

   ---

   ## 4. Ruang Lingkup

   ### In Scope

   - Dashboard web lokal dengan Streamlit.
   - Upload Excel `.xlsx` dan CSV `.csv`.
   - Validasi dan preview data sebelum diproses.
   - Pengiriman WhatsApp bulk secara ad hoc.
   - Penjadwalan WhatsApp berdasarkan tanggal dan waktu pengiriman.
   - Persistence database untuk job, recipients, attempt, status, konfigurasi, dan event webhook.
   - Integrasi OpenWA yang berjalan dalam container terpisah.
   - Queue/scheduler yang tahan restart.
   - Monitoring status job dan recipient pada dashboard.
   - Konfigurasi melalui dashboard dan/atau file environment.
   - Dokumentasi dan log proyek ke Obsidian Hermes Knowledge format OKF.

   ### Out of Scope (MVP)

   - Multi-user account, RBAC, organisasi/tenant, atau billing.
   - Kampanye pemasaran skala besar.
   - Scraping nomor WhatsApp atau contact discovery.
   - Pengiriman ke kontak tanpa dasar komunikasi/izin yang sah.
   - Upaya melewati sistem proteksi atau pembatasan Meta/WhatsApp.
   - Mobile application.
   - Analytics marketing kompleks, A/B testing, dan CRM penuh.

   ---

   ## 5. Prinsip Kepatuhan dan Keamanan

   Aplikasi harus digunakan hanya untuk kontak yang memang berhak dihubungi oleh pengguna dan dengan konten yang sesuai kebijakan WhatsApp/Meta.

   ### Guard Pengiriman yang Bertanggung Jawab

   Fitur "WhatsApp Guard Blocker" **tidak boleh** dirancang sebagai mekanisme untuk mengakali, membypass, atau menghindari deteksi/pembatasan WhatsApp/Meta. Implementasikan sebagai **Responsible Sending Guard** untuk mengurangi risiko operasional dan memastikan pengiriman terkendali:

   - Batas maksimum pesan per batch/per jam/per hari yang dapat dikonfigurasi.
   - Delay antar pesan yang dapat dikonfigurasi.
   - Jitter kecil untuk menghindari lonjakan pemrosesan internal (bukan untuk menghindari deteksi).
   - Window/rate limit pengiriman yang dapat dikonfigurasi.
   - Cooldown setelah error beruntun.
   - Pause otomatis jika terjadi error/authentication issue dari OpenWA.
   - Kill switch global untuk menghentikan pengiriman.
   - Audit log lengkap atas job, attempt, dan perubahan konfigurasi.
   - Tidak ada klaim atau jaminan bahwa akun tidak akan diblokir.

   ---

   ## 6. Arsitektur Target

   ### Komponen

   1. **Streamlit Web Dashboard**
      - UI lokal untuk upload data, membuat job, mengubah konfigurasi, dan monitoring.

   2. **Python Application Service**
      - Business logic, data validation, importer, job orchestration, dan API internal.

   3. **Persistent Scheduler / Worker**
      - Mengevaluasi job terjadwal dan menjalankan pengiriman yang eligible.
      - Harus idempotent dan restart-safe.

   4. **Database Lokal**
      - Default MVP: SQLite dengan WAL mode bila sesuai.
      - Arsitektur harus memungkinkan migrasi ke PostgreSQL tanpa perubahan business logic besar.

   5. **OpenWA Container (external dependency)**
      - Dijalankan oleh pengguna.
      - Aplikasi Python berkomunikasi melalui API/endpoint OpenWA yang dikonfigurasi.
      - Credentials, URL endpoint, dan token tidak boleh di-hardcode.

   6. **Webhook Receiver**
      - Endpoint internal untuk menerima event dari OpenWA.
      - Memetakan event ke recipient/message attempt yang relevan dan memperbarui status.

   7. **Obsidian Hermes Knowledge Logger**
      - Menulis dokumentasi keputusan, perubahan arsitektur, bug penting, dan milestone dengan format OKF.

   ### Alur Tingkat Tinggi

   ```text
   Excel/CSV Upload
         ↓
   Validation + Preview
         ↓
   Create Job + Recipient Records (Database)
         ↓
   Tanggal kirim kosong? ── Ya ──> Ad hoc Queue
         │                              ↓
         Tidak                     Sending Guard
         ↓                              ↓
   Scheduled Queue ─────────────> OpenWA Container API
                                       ↓
                                 Webhook / Status Event
                                       ↓
                              Database + Streamlit Dashboard
   ```

   ---

   ## 7. Lokasi dan Struktur Proyek

   Semua source code, konfigurasi proyek, dokumentasi teknis, dan file operasional harus dibuat hanya di:

   ```text
   D:\project\WA-Bulk
   ```

   Struktur awal yang direkomendasikan:

   ```text
   D:\project\WA-Bulk
   ├── app.py                         # Entry point Streamlit
   ├── pyproject.toml                 # Dependency & tooling Python
   ├── README.md
   ├── .env.example
   ├── docker-compose.yml             # Hanya jika diperlukan untuk app/dependency lokal
   ├── src/
   │   ├── config/
   │   ├── domain/
   │   ├── services/
   │   ├── repositories/
   │   ├── integrations/
   │   │   └── openwa_client.py
   │   ├── scheduler/
   │   ├── webhook/
   │   ├── ui/
   │   └── utils/
   ├── tests/
   │   ├── unit/
   │   ├── integration/
   │   └── fixtures/
   ├── data/                          # SQLite database / local runtime data, gitignored
   ├── logs/                          # Runtime log, gitignored
   ├── docs/
   │   ├── architecture.md
   │   ├── runbook.md
   │   └── okf/
   └── scripts/
   ```

   Aturan:
   - Jangan membuat source code di luar `D:\project\WA-Bulk`.
   - Jangan hard-code secrets, nomor telepon, token, host, atau path personal.
   - Gunakan `.env` untuk secret/runtime config; commit hanya `.env.example`.
   - Pisahkan UI, business logic, database repository, scheduler, dan OpenWA integration.

   ---

   ## 8. Data Input Upload

   ### Format Minimal Excel/CSV

   Kolom yang wajib didukung:

   | Kolom | Tipe | Wajib | Deskripsi |
   |---|---:|---:|---|
   | `phone_number` | string | Ya | Nomor WhatsApp tujuan dalam format E.164 yang dinormalisasi, misalnya `628123456789`. |
   | `message` | string | Ya | Isi pesan yang akan dikirim. |
   | `send_at` | datetime/string | Tidak | Tanggal dan jam pengiriman. Jika kosong, pesan diperlakukan sebagai ad hoc/immediate. |

   Kolom tambahan opsional yang boleh didukung kemudian:

   | Kolom | Kegunaan |
   |---|---|
   | `name` | Personalisasi pesan atau tampilan dashboard. |
   | `external_id` | ID referensi dari sumber data pengguna. |
   | `timezone` | Zona waktu per recipient, jika kelak diperlukan. |
   | `template_name` | Identitas template pesan. |
   | `metadata` | JSON/string metadata tambahan. |

   ### Aturan Validasi

   - File wajib `.xlsx` atau `.csv`.
   - Kolom `phone_number` dan `message` wajib ada.
   - Nomor harus dinormalisasi dan divalidasi sebelum masuk queue.
   - Pesan kosong dianggap invalid.
   - `send_at` kosong berarti siap kirim segera, tetapi tetap harus melalui preview dan konfirmasi pengguna.
   - `send_at` yang tidak bisa diparsing harus ditandai invalid, tidak boleh otomatis dikirim.
   - Baris invalid tidak masuk scheduler; tampilkan alasan validasi di dashboard dan sediakan export error report.
   - Deduplikasi minimal berdasarkan `job_id + phone_number + normalized_message + send_at` agar upload yang sama tidak memicu duplikasi tanpa disadari.

   ### Preview Sebelum Submit

   Sebelum membuat job, dashboard wajib menampilkan:

   - Jumlah total baris.
   - Jumlah valid, invalid, ad hoc, dan scheduled.
   - Contoh 10–20 baris hasil normalisasi.
   - Daftar error validasi.
   - Ringkasan jadwal pengiriman.
   - Konfirmasi eksplisit pengguna: **Create Job / Start Sending**.

   ---

   ## 9. Model Status dan State Machine

   ### Job Status

   - `draft`: Upload sudah diproses, belum dikonfirmasi.
   - `queued`: Job siap diproses.
   - `running`: Ada recipient yang sedang diproses.
   - `paused`: Pengiriman dihentikan sementara oleh pengguna/guard.
   - `completed`: Semua recipient mencapai terminal status.
   - `completed_with_errors`: Tidak ada lagi item aktif, tetapi terdapat gagal/invalid.
   - `cancelled`: Dibatalkan pengguna.
   - `blocked`: Terhenti karena dependency, auth, konfigurasi, atau error kritis.

   ### Recipient / Message Status

   - `pending`: Belum eligible untuk dikirim.
   - `scheduled`: Menunggu waktu `send_at`.
   - `queued`: Sudah eligible dan menunggu worker/guard.
   - `sending`: Sedang ada attempt pengiriman.
   - `sent`: OpenWA menerima/menyatakan pengiriman berhasil.
   - `delivered`: Event delivery diterima, bila didukung OpenWA.
   - `read`: Event read diterima, bila didukung OpenWA.
   - `failed`: Gagal setelah retry yang diizinkan habis.
   - `invalid`: Gagal validasi input.
   - `paused`: Ditahan manual/oleh guard.
   - `cancelled`: Dibatalkan pengguna.

   ### Ketentuan Idempotensi

   - Setiap recipient message harus memiliki `idempotency_key` yang stabil.
   - Worker tidak boleh menciptakan pengiriman ganda hanya karena restart, timeout, atau webhook terlambat.
   - Sebelum mengirim, worker wajib mengecek status terminal dan attempt aktif.
   - Jika hasil pengiriman tidak pasti (timeout), tandai sebagai `unknown/pending_reconciliation` secara internal dan lakukan reconciliation terhadap OpenWA/webhook sebelum retry bila memungkinkan.

   ---

   ## 10. Fitur Fungsional

   ### F1 — Bulk WhatsApp Ad Hoc

   Pengguna dapat mengunggah Excel/CSV dengan `send_at` kosong dan membuat job pengiriman segera.

   Acceptance criteria:
   - File dapat divalidasi dan dipreview sebelum pengiriman.
   - Hanya row valid yang dapat masuk queue.
   - Pengiriman hanya dimulai setelah konfirmasi eksplisit pengguna.
   - Setiap recipient memiliki status individual di dashboard.
   - Pengguna dapat pause, resume, dan cancel job.

   ### F2 — Scheduler Pengiriman

   Pengguna dapat menjadwalkan pesan melalui nilai `send_at` dalam Excel/CSV.

   Acceptance criteria:
   - Sistem menyimpan jadwal di database persisten, bukan hanya memory process.
   - Pesan tidak diproses sebelum `send_at`.
   - Scheduler berjalan di zona waktu yang dikonfigurasi; default `Asia/Jakarta`.
   - Pesan terlambat karena app/container mati ditandai sebagai due saat aplikasi aktif kembali, lalu diproses sesuai policy recovery.
   - Pengguna dapat melihat jadwal dan status tiap message.

   ### F3 — Responsible Sending Guard

   Sistem menerapkan guard untuk pengiriman yang terkendali, bukan fitur bypass proteksi platform.

   Acceptance criteria:
   - Konfigurasi minimal: `max_messages_per_minute`, `max_messages_per_hour`, `max_messages_per_day`, `min_delay_seconds`, `max_delay_seconds`, `batch_size`, `cooldown_after_consecutive_failures`, dan `max_retries`.
   - Worker mematuhi limit yang aktif sebelum mengirim message berikutnya.
   - Sistem mendukung interval bervariasi dalam rentang konfigurasi.
   - Jika error beruntun melampaui threshold, job dipause/blocked dan pengguna diberi informasi jelas.
   - Ada kill switch global yang menghentikan attempt baru tanpa menghapus data job.
   - Dashboard menjelaskan bahwa guard adalah kontrol operasional dan tidak menjamin bebas blokir.

   ### F4 — Working Hours

   Sistem memiliki pembatasan jam kerja/pengiriman yang configurable.

   Acceptance criteria:
   - Konfigurasi minimal: `enabled`, `timezone`, `start_time`, `end_time`, dan daftar hari aktif.
   - Untuk fase awal, default harus mengizinkan 24 jam per hari (`enabled=false` atau window `00:00–23:59`).
   - Jika message due di luar jam aktif, status tetap `scheduled/queued` sampai window berikutnya.
   - Perubahan konfigurasi tidak menghapus job yang sudah ada.

   ### F5 — Konfigurasi

   Pengguna dapat mengatur perilaku utama tanpa mengubah source code.

   Acceptance criteria:
   - Pengaturan disimpan persisten di database dan/atau `.env` untuk secret.
   - Dashboard memiliki halaman Settings minimal untuk guard, working hours, retry policy, timezone, dan OpenWA base URL non-secret jika diperlukan.
   - Secret/token harus dikelola melalui `.env`, tidak ditampilkan penuh di UI/log.
   - Perubahan setting dicatat di audit log.

   ### F6 — Webhook Tracking

   Aplikasi menyediakan webhook receiver untuk event dari OpenWA.

   Acceptance criteria:
   - Endpoint webhook dapat dikonfigurasi dan memiliki secret/signature validation jika OpenWA mendukungnya.
   - Event mentah disimpan untuk audit/debug (dengan redaksi data sensitif seperlunya).
   - Event dipetakan ke recipient/attempt menggunakan message ID/correlation ID bila tersedia.
   - Dashboard memperbarui status menjadi `sent`, `delivered`, `read`, atau `failed` sesuai event yang valid.
   - Event duplikat harus aman diproses berulang (idempotent).
   - Event tidak dikenal tidak boleh merusak worker; simpan untuk investigasi.

   ### F7 — Dashboard Streamlit

   Dashboard harus berjalan lokal memakai Streamlit dan menyediakan halaman berikut:

   1. **Upload & Create Job**
      - Upload Excel/CSV.
      - Preview, validasi, dan confirmation.
      - Pilihan mengirim segera atau mengikuti `send_at` dari file.

   2. **Jobs**
      - Daftar job, status, jumlah recipient, progress, created time, dan aksi pause/resume/cancel.

   3. **Job Detail**
      - Status tiap recipient.
      - Filter berdasarkan status, tanggal, dan nomor.
      - Riwayat attempt/error.
      - Tombol retry untuk recipient failed (dengan konfirmasi).

   4. **Scheduler / Queue Monitor**
      - Jumlah item due, scheduled, queued, sending, failed, paused.
      - Waktu scheduler terakhir berjalan dan health worker.

   5. **Settings**
      - Guard, working hours, retry, timezone, OpenWA connectivity, dan webhook configuration.

   6. **Logs / Audit**
      - Ringkasan error, event webhook, dan perubahan konfigurasi.

   ---

   ## 11. Recovery Setelah Komputer/Container Mati

   ### Tujuan

   Jika komputer, aplikasi, atau container restart, sistem harus dapat melanjutkan pekerjaan tanpa kehilangan jadwal dan tanpa menduplikasi pengiriman yang sudah berhasil.

   ### Acceptance Criteria

   - Semua data job, recipient, jadwal, attempt, event, dan setting tersimpan persisten di database.
   - Saat application/worker mulai:
   1. Jalankan database migration/health check.
   2. Pulihkan scheduler.
   3. Cari record dengan status `scheduled` atau `queued` yang sudah due.
   4. Requeue record yang eligible sesuai working hours dan guard.
   5. Rekonsiliasi record `sending` atau `unknown` dari shutdown sebelumnya sebelum mengirim ulang.
   - Retry otomatis hanya berlaku untuk error yang diklasifikasikan retryable, sesuai `max_retries` dan backoff policy.
   - Record terminal (`sent`, `delivered`, `read`, `failed`, `cancelled`, `invalid`) tidak boleh dikirim ulang otomatis kecuali pengguna menekan retry eksplisit.
   - Dashboard menampilkan recovery summary setelah startup: jumlah requeued, reconciled, skipped, dan blocked.

   ### Kebijakan Restart

   - Scheduler tidak bergantung pada timer in-memory saja.
   - Jangan menganggap service hidup 24/7 tanpa persistence.
   - Untuk skenario container OpenWA belum sehat, tahan job sebagai `blocked/paused`; jangan terus melakukan retry agresif.

   ---

   ## 12. Integrasi OpenWA

   ### Asumsi

   - Pengguna menjalankan `rmyndharis/OpenWA` dalam container.
   - Aplikasi WA-Bulk tidak bertugas membangun ulang OpenWA, kecuali diperlukan adapter/integrasi.

   ### Requirements Adapter

   Buat abstraction `OpenWAClient` agar detail endpoint/library tidak menyebar ke business logic.

   Interface minimal konseptual:

   ```python
   class OpenWAClient:
      def health_check(self) -> bool: ...
      def send_text(self, phone_number: str, message: str, idempotency_key: str) -> SendResult: ...
      def get_message_status(self, provider_message_id: str) -> MessageStatus | None: ...
   ```

   Acceptance criteria:
   - Base URL, token, timeout, dan parameter koneksi dibaca dari environment/config.
   - Semua request memiliki timeout dan error handling terstruktur.
   - Response provider disimpan secara aman untuk audit/debug.
   - Provider message ID disimpan untuk korelasi webhook.
   - Jika capability OpenWA berbeda dari asumsi ini, Engineer wajib mendokumentasikan mapping aktual endpoint/event di `docs/openwa_integration.md` sebelum menyelesaikan integrasi.

   ---

   ## 13. Non-Functional Requirements

   ### Maintainability

   - Gunakan struktur modular dan layer yang jelas: UI, domain/service, repository, scheduler, integration, webhook.
   - Business logic tidak boleh tergantung langsung pada Streamlit.
   - Business logic tidak boleh memanggil OpenWA secara langsung tanpa adapter/client layer.
   - Gunakan typing Python secara konsisten.
   - Gunakan formatter/linter/test tooling yang dipilih proyek (misal `ruff`, `pytest`).
   - Tulis unit test untuk validation, scheduling decision, rate guard, retry policy, dan idempotency logic.
   - Tulis integration test untuk OpenWAClient menggunakan mock/fake server.

   ### Reliability

   - Semua operasi penting dicatat dengan structured logging.
   - Error tidak boleh menyebabkan seluruh worker berhenti tanpa status yang dapat ditelusuri.
   - Semua perubahan status harus atomic bila database mendukung transaction.
   - Gunakan UTC untuk penyimpanan waktu; konversi ke timezone pengguna di UI.

   ### Security & Privacy

   - Jangan masukkan token, cookie WhatsApp, nomor kontak, atau isi pesan nyata ke Git repository.
   - Redaksi/masking nomor telepon pada log dashboard sesuai kebutuhan.
   - Batasi akses dashboard sebagai aplikasi lokal/internal.
   - Validasi input file untuk mencegah parsing error/format tidak valid.
   - Webhook harus memakai secret validation bila capability provider tersedia.

   ### Observability

   - Health status minimal untuk: database, scheduler/worker, OpenWA connection, webhook activity.
   - Log setiap attempt: timestamp, job ID, recipient ID, status sebelum/sesudah, provider ID bila ada, dan error category.
   - Dashboard memuat timestamp last refresh dan tombol refresh manual.

   ---

   ## 14. Konfigurasi Awal

   Contoh `.env.example`:

   ```env
   APP_ENV=development
   APP_TIMEZONE=Asia/Jakarta
   DATABASE_URL=sqlite:///data/wa_bulk.db
   LOG_LEVEL=INFO

   OPENWA_BASE_URL=http://localhost:8000
   OPENWA_API_TOKEN=change_me
   OPENWA_TIMEOUT_SECONDS=30

   WEBHOOK_SECRET=change_me
   WEBHOOK_PUBLIC_URL=http://localhost:8502/webhook/openwa

   SCHEDULER_POLL_SECONDS=15
   MAX_MESSAGES_PER_MINUTE=10
   MAX_MESSAGES_PER_HOUR=100
   MAX_MESSAGES_PER_DAY=500
   MIN_DELAY_SECONDS=5
   MAX_DELAY_SECONDS=15
   BATCH_SIZE=10
   COOLDOWN_AFTER_CONSECUTIVE_FAILURES=5
   COOLDOWN_SECONDS=900
   MAX_RETRIES=3
   RETRY_BACKOFF_SECONDS=60

   WORKING_HOURS_ENABLED=false
   WORKING_HOURS_START=00:00
   WORKING_HOURS_END=23:59
   WORKING_DAYS=mon,tue,wed,thu,fri,sat,sun
   ```

   Nilai di atas hanya contoh konservatif awal dan harus dapat diubah pengguna. Tidak ada konfigurasi yang menjamin akun WhatsApp tidak terkena pembatasan atau blokir.

   ---

   ## 15. Obsidian Hermes Knowledge (OKF)

   Setiap milestone penting, keputusan teknis, perubahan spec, bug penting, dan hasil QA harus dicatat ke Obsidian Hermes Knowledge menggunakan format OKF.

   Jika format OKF sudah tersedia di knowledge base, agent wajib mengikuti format yang ada. Jika belum tersedia, gunakan template baseline berikut dan beri label `OKF-DRAFT` sampai format resmi diberikan:

   ```markdown
   ---
   type: okf
   project: WA-Bulk
   date: YYYY-MM-DD
   status: draft | active | blocked | done
   tags:
   - wa-bulk
   - hermes
   - engineering
   ---

   # [OKF] Judul Catatan

   ## Objective
   Tujuan atau konteks catatan.

   ## Knowledge / Facts
   - Fakta yang terverifikasi.
   - Keputusan atau hasil implementasi.

   ## Decision
   - Keputusan yang diambil.
   - Alasan singkat.

   ## Follow-up
   - [ ] Tindakan berikutnya.

   ## Links
   - Project: `D:\project\WA-Bulk`
   - Task/Kanban: [ID atau link]
   - Dokumen terkait: [link]
   ```

   Catatan OKF minimum:
   - Initial architecture decision.
   - Kontrak/mapping aktual OpenWA API dan webhook.
   - Perubahan database schema/migration penting.
   - Perubahan policy guard atau retry.
   - Bug/recovery incident penting.
   - Hasil QA milestone.

   ---

   ## 16. Definition of Done

   Sebuah task dianggap selesai bila:

   - Acceptance criteria task terpenuhi.
   - Kode berada hanya di `D:\project\WA-Bulk`.
   - Kode memiliki test yang relevan dan test tersebut dijalankan.
   - Dokumentasi teknis terkait diperbarui.
   - Tidak ada secret/data sensitif yang masuk source control.
   - Review QA menghasilkan `pass`, atau issue minor didokumentasikan dan disetujui PM.
   - Jika keputusan/temuan penting terjadi, sudah dibuat catatan OKF di Obsidian Hermes Knowledge.

   Sebuah MVP dianggap selesai bila:

   - Upload Excel/CSV bekerja dengan preview dan validation.
   - Pesan ad hoc dapat dibuat sebagai job dan diproses melalui OpenWA adapter.
   - Pesan terjadwal disimpan persisten dan dikirim saat due.
   - Restart application/worker dapat memulihkan due jobs tanpa duplikasi pengiriman yang jelas.
   - Dashboard menampilkan job progress dan recipient status.
   - Webhook event dapat diterima/disimpan dan memperbarui status bila capability OpenWA tersedia.
   - Guard, working hours, retry, dan OpenWA connection dapat dikonfigurasi.

   ---

   ## 17. Task Breakdown Awal untuk PM

   PM harus membuat task awal di Kanban **Triage** menggunakan urutan dependency berikut:

   1. **Bootstrap repository dan tooling**
      - Buat struktur proyek di `D:\project\WA-Bulk`.
      - Konfigurasi Python, Streamlit, linting, testing, `.env.example`, logging.

   2. **Domain model dan database persistence**
      - Model Job, RecipientMessage, SendAttempt, WebhookEvent, AppConfig, AuditLog.
      - Migration/schema SQLite dan repository layer.

   3. **Import Excel/CSV dan data validation**
      - Parsing, normalisasi nomor, validasi message/send_at, dedupe, error report.

   4. **Streamlit Upload dan Job Creation UI**
      - Upload, preview, validation result, confirmation, create draft/queued job.

   5. **OpenWA client adapter dan health check**
      - Config-based client, timeout/error mapping, fake/mock integration tests.

   6. **Worker dan scheduler persistence**
      - Poller/worker, due item selection, state transitions, restart recovery.

   7. **Responsible Sending Guard**
      - Rate limit, delay/jitter internal, batch, cooldown, kill switch, configuration.

   8. **Pengiriman ad hoc dan scheduled end-to-end**
      - Job creation sampai attempt dan status per recipient.

   9. **Webhook receiver dan event reconciliation**
      - Endpoint, event persistence, correlation provider ID, idempotent update.

   10. **Dashboard monitoring dan job control**
      - Jobs, job detail, filters, pause/resume/cancel/retry, scheduler health.

   11. **Settings dan audit log**
      - Guard, working hours, retry policy, timezone, OpenWA configuration management.

   12. **Recovery, QA, docs, dan OKF**
      - Restart scenarios, tests, runbook, architecture doc, OpenWA mapping doc, OKF records.

   ---

   ## 18. Pertanyaan Terbuka yang Harus Dijawab PM Sebelum/selama Implementasi

   - Endpoint API OpenWA versi container yang digunakan: base URL, auth, format send text, health endpoint, dan payload response.
   - Capability webhook OpenWA: jenis event, signature/secret, provider message ID, delivery/read status.
   - Cara OpenWA menyimpan autentikasi/session WhatsApp di container agar tetap persisten setelah restart.
   - Apakah Streamlit, worker, dan webhook receiver perlu berjalan dalam satu process/container atau dipisah menjadi service terpisah.
   - Lokasi vault/path Obsidian Hermes Knowledge dan format OKF resmi yang sudah dipakai pengguna.
   - Kebijakan default untuk pesan overdue setelah downtime: kirim langsung saat recovery, tunda ke window berikutnya, atau minta konfirmasi pengguna.

   Aturan: Jika jawaban pertanyaan terbuka memengaruhi keamanan, integrasi, atau kemungkinan duplikasi pengiriman, pindahkan task terkait ke **Blocked** dan dokumentasikan kebutuhan klarifikasi. Jangan mengarang endpoint atau capability OpenWA.
