"""Source-of-truth drift detector for sidebar/page-header navigation.

Ensures every page header title resolves to a single emoji from PAGE_DEFS,
so renaming or re-emojiing a nav item only needs to touch `common.py`.

The page is allowed to pass an explicit `icon=...` arg (for sub-page
variants), but if the page passes no icon the resolved icon MUST match
ICON_MAP[title]. This catches the most common drift: copy-pasting a
`render_page_header("Foo", ..., "X")` call where "X" is not the canonical
icon for "Foo".
"""
from src.ui.common import ICON_MAP, PAGE_DEFS, render_page_header


def test_page_defs_has_seven_entries():
    """Guard against silent page add/remove."""
    assert len(PAGE_DEFS) == 7


def test_page_defs_keys_unique():
    keys = [k for k, _, _ in PAGE_DEFS]
    assert len(keys) == len(set(keys)), f"Duplicate page key: {keys}"


def test_page_defs_emojis_unique():
    """Two pages with the same emoji = design smell (hard to scan sidebar)."""
    icons = [i for _, i, _ in PAGE_DEFS]
    assert len(icons) == len(set(icons)), f"Duplicate page emoji: {icons}"


def test_icon_map_covers_all_pages():
    keys = [k for k, _, _ in PAGE_DEFS]
    for k in keys:
        assert k in ICON_MAP, f"{k!r} missing from ICON_MAP"
        assert ICON_MAP[k], f"Empty emoji for {k!r}"


def test_page_header_uses_icon_map_when_icon_omitted(monkeypatch):
    """render_page_header('Upload & Create Job') must pick up 📤 from ICON_MAP."""
    from src.ui import common

    captured = {}

    def fake_markdown(html, **kwargs):
        # extract the emoji from the wa-logo div
        import re

        m = re.search(r'class="wa-logo">([^<]+)<', html)
        if m:
            captured["icon"] = m.group(1)

    monkeypatch.setattr(common.st, "markdown", fake_markdown)
    render_page_header("Upload & Create Job", "subtitle")
    assert captured.get("icon") == "📤"


def test_page_header_explicit_icon_overrides_icon_map(monkeypatch):
    """Explicit icon= wins (e.g. sub-page variant)."""
    from src.ui import common

    captured = {}

    def fake_markdown(html, **kwargs):
        import re

        m = re.search(r'class="wa-logo">([^<]+)<', html)
        if m:
            captured["icon"] = m.group(1)

    monkeypatch.setattr(common.st, "markdown", fake_markdown)
    render_page_header("Upload & Create Job", "subtitle", icon="🆕")
    assert captured.get("icon") == "🆕"


def test_page_header_unknown_title_falls_back(monkeypatch):
    """Unknown title (not in PAGE_DEFS) gets the safe 💬 fallback, not crash."""
    from src.ui import common

    captured = {}

    def fake_markdown(html, **kwargs):
        import re

        m = re.search(r'class="wa-logo">([^<]+)<', html)
        if m:
            captured["icon"] = m.group(1)

    monkeypatch.setattr(common.st, "markdown", fake_markdown)
    render_page_header("Totally New Page", "subtitle")
    assert captured.get("icon") == "💬"
