# WA-Bulk UI/UX Polish — 2026-09-05

## Goal
Perbaiki UI/UX WA-Bulk untuk target owner/admin (Alif) yang teknis-savvy tapi mau lebih intuitif. Pertahankan setting via dashboard (kekuatan utama: hot-reload, no .env edit). Polish existing layout, jangan redesign fundamental.

## Skills Active
- `developing-with-streamlit` (Streamlit 1.49.1 patterns; version mismatch — pakai heuristik, gak bisa load bundled refs)
- `claude-design` (design process + taste, anti-slop diagnostic)
- `popular-web-designs` (54 design systems available on demand)

## Current State (Survey 2026-09-05)
**Pages** (`app.py` router): Setup, Upload & Create Job, Jobs, Job Detail, Scheduler/Queue, Settings (tabs: Guard, Working Hours, Danger Zone), Logs/Audit

**Already good**:
- Dark gradient sidebar, branding header, OpenWA health badge
- Guard banner top-of-page (kill switch + off-hours warning)
- Metric cards dengan border + shadow
- Status color helper
- `common.py` udah punya CSS injection (guarded against re-injection)
- Each page punya `render_page_header` icon block

**Pain points to fix (Polish scope)**:
1. **Inconsistent tone** — emoji overload di beberapa tempat (sidebar + page headers), tapi status badges udah clean
2. **Setup page tutorial** — masih perlu alur 5-langkah, masih punya terminologi teknis (curl, .env, Docker). Bisa di-flatten jadi wizard progresif
3. **Settings tabs** — Guard form banyak field (8 number inputs) tanpa grouping visual. Working Hours preview pakai markdown berat. Danger Zone ada raw HTML gradient.
4. **Job Detail table** — `Pesan` column truncate pake `...` (42 char) bisa break UTF-8 mid-character; gak ada copy-to-clipboard
5. **Scheduler page** — `bar_chart` pake color hardcoded `#22c55e` (claude-design anti-slop: oklch atau palette yang chosen, bukan chosen by AI)
6. **Common footer** — `🫶✨🚀` emoji di footer agak self-indulgent untuk "professional UI" (claude-design anti-slop: emoji unless brand uses them)
7. **No loading states** — beberapa page langsung render empty state tanpa spinner
8. **No keyboard hints** — kill switch, pause/resume gak ada shortcut
9. **Settings → Danger Zone** — masih ada raw `<div style="background: linear-gradient..."` inline yang redundant dengan CSS di `common.py`
10. **No empty-state illustration** — Jobs, Job Detail, Logs page semua cuma `st.info("Belum ada ...")` plain text

## Phases

### Phase 1: Setup Wizard Restructure — DONE ✅
- Goal: Setup page yang "iseng, orang awam gak takut"
- Status: 4 patches applied
- Output: `src/ui/pages_setup.py` updated (live progress chip, rich result cards, collapsed tutorial steps)
- Verification: pending

### Phase 2: Settings Form Grouping
- Goal: Reduce cognitive load di Guard tab (8 number inputs) dan Working Hours
- Tasks:
  - Group guard fields jadi 3 cards: "Rate Limit" / "Delay & Batch" / "Safety"
  - Working Hours: pake `st.time_input` instead of text_input HH:MM (no regex needed)
  - Days picker ganti dari comma-separated text ke `st.multiselect` weekday
  - Remove inline gradient di Danger Zone header (pake CSS class di common.py)
- Output: `src/ui/pages_settings.py` + small `common.py` CSS additions
- Verification: 50/50 pytest pass

### Phase 3: Visual Consistency Sweep
- Goal: Hapus inconsistency yang nge-distract
- Tasks:
  - Remove footer emoji `🫶✨🚀` di `app.py` line 42 + `pages_settings.py` line 273 (claude-design anti-slop)
  - Replace hardcoded `#22c55e` di bar_chart dengan `palette.success` CSS var
  - Standardize page header (kadang ada emoji besar di tengah, kadang di logo box)
  - Add subtle empty-state illustrations (emoji + caption) for Jobs, Job Detail, Logs
- Output: multiple files, all small edits
- Verification: visual diff via screenshot

### Phase 4: Job Detail Polish
- Goal: Recipient table yang gak break UTF-8 dan lebih usable
- Tasks:
  - Replace `Pesan[:42]+'...'` dengan proper truncation helper that respects UTF-8 boundary
  - Add copy-to-clipboard button per row (using `st.code` + button is hacky; use clipboard via `st.components.v2` if available, else expand-then-copy)
  - Add "Last attempt time" column for failed recipients (quick triage)
- Output: `src/ui/pages_dashboard.py` (render_job_detail)
- Verification: 50/50 pytest pass

### Phase 5: Common Footer + Misc
- Goal: Bersihkan cruft
- Tasks:
  - Decide footer: keep "built 4 life" or remove? (claude-design: keep if intentional, remove if AI-generic)
  - Sidebar quick-action buttons (🔄 📖) — keep or remove?
  - Audit Log "raw payload peek" — already inside expander, fine
- Output: final cleanup
- Verification: pytest + visual

## Decisions Locked
- **Scope**: Polish only, not full redesign
- **Audience**: Owner/admin teknis-savvy (default assumption since user didn't respond)
- **No mockup HTML first** — gas edit langsung, trust existing layout
- **Dashboard admin link**: skip (not in user request)
- **Skills used**: developing-with-streamlit (heuristik, gak load refs karena version mismatch), claude-design (anti-slop diagnostic + tone), popular-web-designs (skip — gak perlu brand mimic, ini functional tool)

## Files to Modify
1. `src/ui/pages_setup.py` (Phase 1)
2. `src/ui/pages_settings.py` (Phase 2 + Phase 5)
3. `src/ui/pages_upload.py` (Phase 3 — small)
4. `src/ui/pages_dashboard.py` (Phase 4 + Phase 3)
5. `src/ui/common.py` (Phase 2 CSS + Phase 3 footer)
6. `app.py` (Phase 3 footer)

## Verification
- 50/50 pytest must stay pass (5 unit + 1 integration + 50/50 total)
- Manual screenshot diff untuk visual change
- No new warnings di Streamlit 1.49.1 (avoid CCv2 features)

## Errors Encountered
(none yet)

## Notes
- Streamlit 1.49.1 vs skill expects >=1.57. Skill loaded but `discover.py` will exit 2. Using skill knowledge directly (general Streamlit patterns) instead of bundled refs.
- WA-Bulk uses `unsafe_allow_html=True` extensively — keep this pattern (it works, no reason to refactor to v2 components)
