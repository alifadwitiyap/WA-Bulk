# Implementation Notes — Bootstrap Repository & Tooling (E1)

## Asumsi
- Struktur proyek sesuai dengan Section 7 dari Project.md.
- Pengguna menggunakan Windows, tetapi struktur folder menggunakan path POSIX yang kompatibel dengan MSYS/Git Bash.
- Dependensi yang dipilih berdasarkan rekomendasi dalam Section 13 (Maintainability): ruff untuk linting, pytest untuk testing.
- File `.env.example` diisi sesuai contoh di Section 14.
- Entry point Streamlit (`app.py`) dibuat minimal untuk verifikasi bahwa aplikasi dapat dijalankan.

## Struktur Kode
- `pyproject.toml`: Mendefinisikan proyek Python dan dependensi utama.
- `README.md`: Ikhtisar proyek dan instruksi menjalankan.
- `.env.example`: Template konfigurasi environment.
- `app.py`: Entry point Streamlit minimal.
- Direktori `src/` dengan subdirektori sesuai spesifikasi: config, domain, services, repositories, integrations, scheduler, webhook, ui, utils.
- Direktori `tests/` dengan subdirektori unit, integration, fixtures.
- Direktori `data/` untuk database SQLite (di-gitignore melalui .gitimplicit, tetapi belum dibuat file .gitignore).
- Direktori `logs/` untuk file log.
- Direktori `docs/` untuk dokumentasi teknis.
- Direktori `scripts/` untuk skrip bantu.

## Trade-off
- Memilih struktur direktori yang luas dari awal untuk menghindari refaktorisasi nanti, meskipun beberapa direktori mungkin belum digunakan segera.
- Menggunakan `pyproject.toml` dengan format standar PEP 621 untuk deklarasi proyek, yang kompatibel dengan modern tooling seperti pip, build, dan hatch.
- Menghambatkan penggunaan Docker untuk MVP demi kecenderungan berdasarkan Section 6 (Arsitektur Target) yang menyebutkan docker-compose hanya jika diperlukan.
- Memilih SQLite sebagai database default karena mudah diatur untuk pengembangan lokal, dengan rencana migrasi ke PostgreSQL tanpa perubahan besar pada business logic (menggunakan SQLAlchemy).

## Known Limitations
- Belum ada file `.gitignore` untuk mengabaikan `data/`, `logs/`, dan file-file lokal lainnya.
- Belum mengatur pre-commit hooks secara lengkap (hanya direkomendasikan dalam E1.T3, belum diimplementasikan).
- `app.py` masih sangat minimal dan belum mengimplementasikan fitur upload atau job creation.