"""Regression test for first-paint sidebar consistency.

Bug: on a fresh browser reload the sidebar highlight/index can differ
from the render after the user navigates to another page. The root
cause is a one-way state sync in `render_sidebar()`:

    if "nav_radio" in st.session_state and st.session_state.nav_radio != st.session_state.nav_page:
        st.session_state.nav_radio = st.session_state.nav_page

This only writes nav_page -> nav_radio when nav_radio already exists.
On first paint nav_radio is unset, so the radio widget gets `index`
derived from nav_page but its own persisted state remains unset. After
the user clicks, the on_change callback writes nav_radio -> nav_page,
which is why post-nav renders look correct while the first paint does
not.

The fix makes the sync unconditional (get vs `in`) so nav_radio is
always pre-seeded from nav_page before the radio is rendered, and it
also resets `_css_injected` when nav_page changes so the active-style
CSS is regenerated for the new page context.
"""
from __future__ import annotations

from src.ui import common as c


def _fake_markdown(*_args, **_kwargs):
    pass


def test_fresh_reload_syncs_nav_radio_before_radio(monkeypatch):
    """Fresh reload: nav_page set, nav_radio missing -> nav_radio must be pre-seeded."""
    import streamlit as st

    # Simulate fresh reload: nav_page is set by app.py default; nav_radio is unset.
    for key in ("nav_page", "nav_radio", "_css_injected"):
        st.session_state.pop(key, None)
    st.session_state.nav_page = "Jobs"

    monkeypatch.setattr(c.st, "markdown", _fake_markdown)
    monkeypatch.setattr(c.st, "caption", lambda *a, **k: None)
    monkeypatch.setattr(c.st, "divider", lambda *a, **k: None)

    result = c.render_sidebar()

    assert result == "Jobs"
    assert st.session_state.get("nav_radio") == "Jobs"


def test_nav_page_always_wins_over_nav_radio_on_render(monkeypatch):
    """Even if nav_radio differs, the sidebar must align it to nav_page before returning."""
    import streamlit as st

    for key in ("nav_page", "nav_radio", "_css_injected"):
        st.session_state.pop(key, None)
    st.session_state.nav_page = "Settings"
    st.session_state.nav_radio = "Upload & Create Job"

    monkeypatch.setattr(c.st, "markdown", _fake_markdown)
    monkeypatch.setattr(c.st, "caption", lambda *a, **k: None)
    monkeypatch.setattr(c.st, "divider", lambda *a, **k: None)

    result = c.render_sidebar()

    assert st.session_state.nav_page == "Settings"
    assert st.session_state.nav_radio == "Settings"
    assert result == "Settings"


def test_css_injected_flag_resets_on_page_change(monkeypatch):
    """When nav_page changes between reruns, _css_injected must reset so
    active-style CSS is regenerated for the new page context."""
    import streamlit as st

    for key in ("nav_page", "nav_radio", "_css_injected", "_css_page"):
        st.session_state.pop(key, None)
    # Simulate page change: previous page was "Jobs", now navigated to "Upload & Create Job"
    st.session_state.nav_page = "Upload & Create Job"
    st.session_state.nav_radio = "Upload & Create Job"
    st.session_state._css_page = "Jobs"
    st.session_state._css_injected = True

    monkeypatch.setattr(c.st, "markdown", _fake_markdown)
    monkeypatch.setattr(c.st, "caption", lambda *a, **k: None)
    monkeypatch.setattr(c.st, "divider", lambda *a, **k: None)

    c.render_sidebar()

    assert st.session_state.get("_css_injected") is False


def test_css_injected_flag_stays_true_when_page_unchanged(monkeypatch):
    """When nav_page is unchanged, _css_injected must not be reset."""
    import streamlit as st

    for key in ("nav_page", "nav_radio", "_css_injected", "_css_page"):
        st.session_state.pop(key, None)
    st.session_state.nav_page = "Jobs"
    st.session_state.nav_radio = "Jobs"
    st.session_state._css_page = "Jobs"
    st.session_state._css_injected = True

    monkeypatch.setattr(c.st, "markdown", _fake_markdown)
    monkeypatch.setattr(c.st, "caption", lambda *a, **k: None)
    monkeypatch.setattr(c.st, "divider", lambda *a, **k: None)

    c.render_sidebar()

    assert st.session_state.get("_css_injected") is True
