# Findings — UI/UX Polish

## Skill Loading Results

### developing-with-streamlit
- Installed from `streamlit/agent-skills@main` repo (verified)
- Subpath `developing-with-streamlit/SKILL.md` exists + `scripts/discover.py` (10463 byte)
- **Version mismatch**: SKILL.md expects `Streamlit >=1.57`, WA-Bulk uses 1.49.1
- `discover.py` will exit code 2 (predates bundled skills) — won't auto-load version-specific refs
- Workaround: use skill's general Streamlit knowledge (state management, layout, fragments) directly without version refs. Avoid CCv2 features.

### claude-design
- Bundled at `C:\Users\LENOVO LEGION\AppData\Local\hermes\skills\creative\claude-design\`
- 1.1.0, MIT, by BadTechBandit
- Key principle applied: **Surface-First** — WA-Bulk is a **Monitor** + **Operate** surface (dashboard + admin), NOT Decide/Learn. So no centered hero + 3 cards; use density, glanceable hierarchy.
- Anti-slop diagnostic applied to existing UI:
  - **Tell 1 (tech gradient)**: PRESENT in sidebar (dark blue-slate gradient + green). Color chosen = intentional (WhatsApp green ≈ #25D366, matching brand). Score: 1
  - **Tell 2 (generic tech hue)**: PARTIAL — green accent is brand-tied (WhatsApp), not just "model's favorite indigo". OK
  - **Tell 3 (feature-tile grid)**: ABSENT — current layout is dashboard, not feature cards. Good
  - **Tell 4 (accent rail)**: PARTIAL — Settings page has `border-left:4px solid #dc2626` in kill switch banner. Could be removed, but it semantically means "danger" not decoration. Marginal.
  - **Tell 5 (unearned blur)**: ABSENT
  - **Tell 6 (monument stat)**: ABSENT — `st.metric` is appropriately sized
  - **Tell 7 (icon topper)**: ABSENT — page header has logo+title, not icon-above-every-heading
  - **Tell 8 (center stack)**: ABSENT
  - **Tell 9 (default type)**: ABSENT — uses system font, no Inter default chosen
  - **Tell 10 (wrong surface)**: ABSENT — layouts match Monitor/Operate purpose
  - **Total slop score: 1-2/10** — UI is good
- Anti-slop rules to apply in polish:
  - **Tell 1 (gradient)**: Danger Zone uses raw `linear-gradient(90deg, #7f1d1d, #dc2626)` inline. Should move to CSS class. Current: redundancy + inconsistency.
  - **Tone**: Footer `🫶✨🚀` is decorative AI emoji — `claude-design` says "no emoji unless brand uses them". WA-Bulk doesn't have emoji-as-brand. Remove or justify.

### popular-web-designs
- 54 design systems bundled. NOT used — WA-Bulk is functional tool, not marketing. Brand mimic would be wrong context.

## Current Code Patterns to Preserve
- `st.session_state._css_injected` guard in `common.py` — prevents CSS accumulation on rerun (critical, do not remove)
- `st.session_state.nav_page` migration handling — has comment about Streamlit 1.62 widget key clash
- `common.py:render_guard_banner` — global kill-switch/off-hours warning, called before page body
- Status color helper: `status_color()` in `common.py` — well-implemented
- Working Hours hot-reload via DB row read (not env) — important: don't break

## Patterns to Improve
- `st.number_input` x 8 in Guard form — should group into 3 sub-cards
- `st.text_input` for time (HH:MM regex) — should use `st.time_input` (no validation needed)
- `st.text_input` for days (comma-separated) — should use `st.multiselect` with weekday options
- Footer emoji in `app.py:42` and `pages_settings.py:273` — remove (claude-design anti-slop)

## External Resources Checked
- Streamlit 1.49.1 docs (cached knowledge): `st.time_input` returns `datetime.time`, `st.multiselect` for weekday, `st.tabs` for settings already used
- WA-Bulk `Project.md`, `test_plan.md`, `BREAKDOWN.md` exist (planning history) but planning files for this round (task_plan/findings/progress) are NEW — this is a fresh plan

## Data Flow Notes (not changing)
- `_check_all()` in `pages_setup.py` returns list of `(label, ok, detail)` tuples — easy to reformat to nicer cards
- `load_effective_settings(session)` — DB-overlay on env, hot-reload friendly. Don't break.
- `JobService(session, settings).create_job(...)` — used by upload page, not touching
- Audit log writes to `audit_log` table — Settings page creates AL entries on form save, must keep

## Tech Debt Noted (Out of Scope)
- `pages_dashboard.py:264` — UTF-8 unsafe truncation: `(r.normalized_message[:42] + "…") if len(r.normalized_message) > 42 else r.normalized_message`. If char at position 42 is a multi-byte sequence head, slicing yields broken character. Fix in Phase 4.
- `pages_dashboard.py:382` — hardcoded color `#22c55e` in `st.bar_chart`. Should use CSS var.
- `common.py` — CSS is one big inline string. Not refactoring to file (would need extra file load logic, not worth it for 1 file).
- `pages_settings.py:178-183` — Danger Zone inline gradient HTML. Move to CSS class.

## User-Facing Copy Suggestions (Phase 1)
- "Belum ada audit log" → "Belum ada aktivitas tercatat — mulai dengan upload job pertama Anda"
- "Belum ada job" → "Belum ada job. Siap kirim WA massal pertama?"
- "Belum ada recipient — upload job dulu" → "Belum ada antrian — Upload & Create Job untuk mulai"
- Footer: remove `🫶✨🚀` (claude-design: "decorative AI emoji not tied to brand")
- "drop file di atas untuk mulai" → "Drag & drop atau klik untuk pilih file (.xlsx / .csv)"
