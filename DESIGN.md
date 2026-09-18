# DESIGN.md — WA-Bulk UI Design System

> Source of truth untuk visual overhaul. Replaces `design-system/wa-bulk/MASTER.md` (stale light-theme template).
> Generated: 2026-09-18. Research: Comet + Kimi K3 (`docs/ui-research-kimi-k3.md`). Audit: codebase scan commit `5ade570`.

---

## Arah Visual

**Taste direction:** Operational dashboard, dark-first, calm UI.
Single internal user managing WhatsApp bulk sends. High data density, fast scanning, long sessions. Not a landing page. Not editorial.

**References (from Kimi K3 research):**
- Surface elevation via color luminance steps, not box-shadow (dark mode shadow invisible)
- Semantic tokens over named colors
- Border-subtle as separator, not heavy grid lines
- Monospace only for IDs/timestamps/code; sans for everything else
- No glassmorphism, no neumorphism, no decorative gradients

**Anti-patterns (explicitly rejected):**
- Glassmorphism / backdrop-blur on cards
- Gradient backgrounds on containers or nav items
- Box-shadow as primary elevation signal
- ALL-CAPS labels everywhere (use sparingly for metric labels only)
- Emoji as functional icons (emojis in PAGE_DEFS/sidebar are personal brand elements — NO-TOUCH per user rule)
- Light-theme color values leaking into dark components

---

## Color Tokens

Dark-first. 3 surface levels via luminance stepping (~6-8% per level). No pure black/white.

| Token | Hex | Usage |
|-------|-----|-------|
| `--wa-bg` | `#0F172A` | Page background (surface-base) |
| `--wa-card` | `#1E293B` | Cards, containers, sidebar buttons (surface-raised) |
| `--wa-muted` | `#1E293B` | Expander headers, muted backgrounds |
| `--wa-fg` | `#F1F5F9` | Primary text |
| `--wa-muted-fg` | `#94A3B8` | Secondary text, captions, labels |
| `--wa-border` | `#334155` | Card borders, dividers, input borders |
| `--wa-accent` | `#047857` | Primary CTA, active nav, health badge OK |
| `--wa-on-accent` | `#FFFFFF` | Text on accent background |
| `--wa-destructive` | `#EF4444` | Error states, kill switch |
| `--wa-ring` | `#047857` | Focus ring color |
| `--wa-primary` | `#0F172A` | Sidebar background |

<!-- Warning border-left accent for alert cards / inline badges.
     DESIGN.md body palette uses #78350F for the warning *border*; this
     darker amber-700 (#B45309) is the text-bearing badge variant so
     white badge text keeps WCAG AA (5.02:1). -->

### Semantic Status Colors (dark-mode adjusted)

| State | Background | Text | Border |
|-------|-----------|------|--------|
| Success / ON TIME | `#052E16` | `#86EFAC` | `#166534` |
| Warning / OFF TIME | `#451A03` | `#FCD34D` | `#78350F` |
| Error / Kill Switch | `#450A0A` | `#FCA5A5` | `#7F1D1D` |
| Info / Neutral | `#1E293B` | `#CBD5E1` | `#334155` |

Mapped to CSS classes: `.wa-check-card.wa-status-ok`, `.wa-check-card.wa-status-err`.

---

## Typography

**Font stack:** `'Inter', -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif`
Loaded via Google Fonts `@import` in `_inject_css()`.
**Note (2026-09-18, perf fix):** the remote `@import` was removed — it is a
render-blocking round-trip re-fetched on every Streamlit rerun since the
style block is re-injected per interaction. Stack now degrades to the native
OS UI font. Re-add a self-hosted `static/inter.woff2` if pixel-exact Inter
is required.

**Scale (tight range for data-dense dashboard):**

| Role | Size | Weight | Line-height | Letter-spacing |
|------|------|--------|-------------|----------------|
| Page title (h1/h2) | 20px | 700 | 1.2 | -0.01em |
| Section heading (h3/h4) | 16px | 700 | 1.3 | -0.01em |
| Body text | 14px | 400 | 1.5 | normal |
| Caption / helper | 12-13px | 400 | 1.5 | 0.01em |
| Metric label | 11px | 600 | 1.4 | 0.04em, UPPERCASE |
| Table header | 13px | 600 | 1.4 | 0.02em |
| Code / monospace | 13px | 400 | 1.5 | normal |

**Rules:**
- Inter applied via scoped selectors only (`.stMarkdown p`, `.stCaption`, `[data-testid="stMetricValue"]`, etc.)
- Material Symbols / Streamlit internal icon fonts explicitly protected from override
- No text below 11px
- Monospace only for `st.code()`, inline backtick content, IDs, timestamps

---

## Spacing

Density: high (operational tool, single user, data-heavy).

| Token | Value | Usage |
|-------|-------|-------|
| xs | 4px | Icon gaps, inline spacing |
| sm | 8px | Padding inside chips/badges |
| md | 12px | Card internal padding, section gaps |
| lg | 16px | Standard card padding, form spacing |
| xl | 20px | Section margins |
| 2xl | 24px | Page-level vertical rhythm |

- Card padding: 14-16px
- Border radius: 8px (buttons, inputs, badges), 10px (cards, metrics, dataframes), 14px (empty states)
- Touch target minimum: 44x44px (all buttons, nav items)
- Gap between form fields: 8px default (Streamlit native)

---

## Layout & Navigation

**Structure:** Fixed left sidebar + scrollable main content. Streamlit `layout="wide"`.

**Sidebar:**
- Background: `--wa-primary` (#0F172A), flat solid (no gradient)
- Nav items: pill-style radio buttons, hidden native dot via CSS
- Active state: solid `--wa-accent` (#059669) background, nth-child CSS injection per rerun
- Brand block: logo emoji + "WA-Bulk" + subtitle at top
- Health badge: flat colored pill (green/amber/slate)
- Footer caption: "Alur" flow description + version
- Quick action buttons: `.wa-sidebar-btn` class, dark card style

**Main content:**
- Page header: `.wa-header` flex row with `.wa-logo` accent square + title + subtitle
- Two-column layouts common: [form/content] left, [help/info] right
- Column ratios vary per page (1.5:1 upload, 1.25:1 setup, 1.1:1.6 detail)

**Responsive:**
- Breakpoint: 768px
- Below 768px: sidebar collapses to slide-in drawer, main content full-width, metric font scales down
- Sidebar footer caption hidden on mobile

---

## Component Specs

### Buttons
- Default: `--wa-card` bg, `--wa-border` border, 8px radius, 14px weight 600, min-height 44px
- Primary: `--wa-accent` bg, white text, no border, weight 700
- Hover: subtle bg change to `--wa-muted`, no transform, no shadow
- Disabled: Streamlit native opacity handling
- No translateY, no box-shadow transitions

### Cards / Containers
- `st.container(border=True)` styled via CSS: `--wa-card` bg, `--wa-border` border, 10px radius
- Inline HTML cards (job summary, empty state): use dark token values directly
- Elevation via surface color step, never via box-shadow

### Metrics
- `st.metric`: `--wa-card` bg, `--wa-border` border, 10px radius, 14px 16px padding
- Label: 11px uppercase weight 600 `--wa-muted-fg`
- Value: weight 700 `--wa-fg`
- Hover: subtle 2px 8px shadow (only interaction feedback)

### Dataframes / Tables
- `st.dataframe`: 10px radius, `--wa-border` border, no shadow
- Row height: Streamlit default (dense enough)
- Progress bars: native green fill

### Inputs
- Focus ring: `--wa-ring` (#059669) with 3px rgba spread
- Max-width: 100% enforced
- Placeholder: Streamlit dark theme default (inherits `--wa-muted-fg`)

### Status Chips / Badges
- Pill shape: 999px radius, 4px 10-12px padding, 12px weight 700
- Dark semantic backgrounds (see Color Tokens table above)
- Classes: `.wa-badge`, `.wa-check-card.wa-status-ok`, `.wa-check-card.wa-status-err`

### Alerts / Banners
- `st.error`, `st.warning`, `st.success`, `st.info`: 8px radius, `--wa-border` border
- Guard banner: Streamlit native alert styling (dark-adapted via config.toml theme)

### Expanders
- Header: `--wa-muted` bg, `--wa-border` border, 8px radius, 14px weight 600

### Empty States
- Centered card: `--wa-card` bg, dashed `--wa-border`, 14px radius
- Emoji icon (personal brand element — NO-TOUCH)
- Title: `--wa-fg` 15px weight 700
- Hint: `--wa-muted-fg` 13px

---

## States

| State | Behavior |
|-------|----------|
| Default | As component specs above |
| Hover | Subtle bg shift to `--wa-muted`, no transform/shadow |
| Focus-visible | `--wa-ring` outline 3px spread |
| Active | Same as hover (no press animation) |
| Disabled | Streamlit native opacity reduction |
| Loading | `st.spinner` native (dark-adapted) |
| Empty | Dashed border empty state card |
| Error | `--wa-destructive` accent, red-tinted bg where applicable |

---

## Motion

- Transitions: 150-200ms ease on background-color, border-color only
- No transform animations (translateY, scale)
- No decorative motion
- `prefers-reduced-motion: reduce` → all durations forced to 0.01ms

---

## Accessibility

- Contrast: WCAG AA 4.5:1 minimum for all text. Dark palette verified: `#F1F5F9` on `#0F172A` = 15.4:1, `#94A3B8` on `#1E293B` = 5.2:1
- Touch targets: 44x44px minimum on all interactive elements
- Focus rings: visible `--wa-ring` on keyboard navigation
- ARIA labels: present on sidebar quick-action buttons
- Screen reader: `label_visibility="collapsed"` on nav radio with format_func providing context

---

## Branding (NO-TOUCH)

Personal brand elements preserved across all pages:
- Footer signature: `Built 4 Life ♥ — From real life needs to real life solutions.`
  - Rendered in `app.py` (global) and `pages_settings.py`
  - Heart symbol: `&#9829;` colored `#DC2626`
- Sidebar emoji icons in `PAGE_DEFS`: 📤📋👁⚙️🛠️📜🧭
- Logo emoji in sidebar branding: 💬
- `st.balloons()` on job creation success

These are brand-sentiment, not AI slop. Never remove or alter without explicit user approval.

---

## Pages Scope (7 pages)

| Page | File | Key Components |
|------|------|---------------|
| Upload & Create Job | `pages_upload.py` | File uploader, form, preview table, confirmation card, last-created banner |
| Jobs | `pages_dashboard.py` | Metrics row, status chips, dataframe with progress bar, control panel |
| Job Detail | `pages_dashboard.py` | Job picker, summary card, filter row, recipient table, retry/export panel |
| Scheduler / Queue | `pages_dashboard.py` | Queue metrics, bar chart, health row (guard/rate/WH/OpenWA), status table |
| Settings | `pages_settings.py` | Tabbed form (Guard/WH/Danger), kill switch toggle, clear all jobs |
| Logs / Audit | `pages_settings.py` | Filter row, audit dataframe, webhook events table, raw JSON expander |
| Setup | `pages_setup.py` | Credential form, check-all results cards, tutorial expanders |

Out of scope: `pages_graphify.py` (not in sidebar nav, separate concern).

---

## Implementation Strategy

- **CSS injection:** `_inject_css()` in `common.py`, runs every Streamlit rerun (guard removed — Streamlit nukes DOM on interaction)
- **Theme base:** `.streamlit/config.toml` `[theme]` section sets Streamlit-native dark palette
- **Inline HTML:** Minimized. Where unavoidable (status chips, summary cards, empty states), use dark token hex values directly
- **No new dependencies.** Pure CSS overrides + native Streamlit components
- **shadcn/ui:** Incompatible with Streamlit (requires React). Visual principles adopted (flat surfaces, consistent radii, semantic colors) but implemented via CSS

---

## Verification Checklist

Before marking complete:
- [ ] All 7 pages render consistently in dark mode
- [ ] No white/light backgrounds visible anywhere
- [ ] No `keyboard_arrow_right` or unrendered ligature text
- [ ] Sidebar nav stays styled after clicking between pages
- [ ] Status chips use dark semantic colors
- [ ] Footer signature "Built 4 Life ♥" present and correct
- [ ] Container healthy: `docker ps` shows `wa-bulk` up
- [ ] Screenshots captured at 1440px width for each page
- [ ] `pytest` passes (existing tests unaffected)
