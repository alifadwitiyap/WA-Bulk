"""Regression test for nav 1-click fix.

Bug: clicking sidebar nav needed 2 clicks. Root cause: `index=keys.index(nav_page)`
forced the radio widget to display the value from session_state, but the
widget's internal state from the click was already the new value. On the
NEXT rerun, the index forced the OLD value back into the radio, so the
first click visually "didn't take" — user had to click again.

Fix: on_change callback synchronously updates `nav_page` from the widget
value when a click is registered. Plus a guard that keeps the widget
value (`nav_radio`) in sync with `nav_page` (which can be set by external
buttons like "Lihat di Jobs" in pages_upload.py).

These tests assert the SHAPE of the fix without spinning up Streamlit.
"""
import sys
import os

# Ensure the project root is importable
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))

from src.ui import common as c


def test_render_sidebar_uses_on_change_callback():
    """The radio widget must register an on_change callback so the widget
    value flows into session_state.nav_page synchronously on each click."""
    import inspect
    src = inspect.getsource(c.render_sidebar)
    assert "on_change" in src, "render_sidebar must pass on_change to st.radio"
    # must reference the widget key
    assert "nav_radio" in src, "render_sidebar must reference nav_radio key"


def test_render_sidebar_keeps_widget_state_in_sync():
    """When nav_page is changed externally (e.g. by 'Lihat di Jobs' button),
    the radio widget's internal state must be re-synced to nav_page BEFORE
    the radio is rendered, otherwise Streamlit's index= would conflict with
    the widget's previous value and emit a warning."""
    import inspect
    src = inspect.getsource(c.render_sidebar)
    # Look for the sync guard
    assert "st.session_state.nav_radio = st.session_state.nav_page" in src, (
        "render_sidebar must keep nav_radio in sync with nav_page"
    )


def test_render_sidebar_does_not_assign_nav_page_after_radio():
    """The post-radio `st.session_state.nav_page = page` line is replaced
    by the on_change callback. If someone re-introduces the late assignment,
    it can race with the callback and reintroduce the 1-click bug."""
    import inspect
    src = inspect.getsource(c.render_sidebar)
    # The OLD line: st.session_state.nav_page = page
    # It must NOT appear after the st.radio(..., on_change=...) call
    # (callback already syncs it). Use a simple substring check.
    assert "st.session_state.nav_page = page" not in src, (
        "render_sidebar must NOT re-assign nav_page from page after radio; "
        "use the on_change callback instead"
    )


def test_callback_updates_nav_page_from_widget_key():
    """Verify the callback signature: it reads from the widget key
    (st.session_state.nav_radio) and writes to nav_page."""
    import inspect
    src = inspect.getsource(c.render_sidebar)
    # The on_change callback must touch both keys
    assert "st.session_state.nav_radio" in src
    # The body of the callback should be visible in the source
    assert "nav_page" in src
