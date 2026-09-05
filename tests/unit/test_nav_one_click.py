"""Regression test for sidebar nav rendering and active-state highlighting.

Bug history (2026-09-05):
  - Original nav used `st.radio` with CSS `:has(input:checked)` for
    the active highlight. Streamlit's CSS parser silently strips
    `:has()` selectors, so the highlight never applied.
  - A JS-based fallback was added to inject inline styles on the
    active item. react-markdown strips <script> tags inside
    `st.markdown(unsafe_allow_html=True)`, so JS never ran.
  - Net effect: nav looked inconsistent. Sometimes a red dot
    appeared (radio circle), the green gradient never did.

Fix (2026-09-05, current approach):
  - Keep st.radio for the nav widget.
  - Hide the native radio dot (the red-dot inconsistency).
  - Apply active-state highlight via nth-child CSS rules emitted
    server-side from `render_sidebar()`. The rule for position N
    sets the green gradient on the Nth child of the radiogroup.
    Server-side state `st.session_state.nav_page` controls N, so
    the highlight is consistent across fresh load and post-nav-switch
    (no client-side JS needed; no `:has()`; no inline styles).
  - nth-child is a CSS2 baseline selector, fully supported by the
    Streamlit CSS parser.

These tests assert the SHAPE of the implementation.
"""
import sys
import os

# Ensure the project root is importable
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))

from src.ui import common as c


def test_render_sidebar_uses_radio():
    """The nav must use st.radio (single container for all items).
    Custom button-based nav was tried but Streamlit renders each
    st.button in its own parent div, breaking CSS sibling selectors."""
    import inspect
    src = inspect.getsource(c.render_sidebar)
    assert "st.radio(" in src, "render_sidebar must call st.radio() for nav"


def test_render_sidebar_emits_nth_child_active_style():
    """A <style> block with nth-child rules for each PAGE_DEFS position
    must be emitted, so the active item gets the green gradient
    server-side. The :has() approach was stripped by Streamlit's CSS
    parser; nth-child is CSS2 and survives."""
    import inspect
    src = inspect.getsource(c.render_sidebar)
    assert "nth-child" in src, (
        "render_sidebar must use nth-child CSS selectors for the active item"
    )
    assert "linear-gradient(90deg, #22c55e" in src, (
        "render_sidebar's nth-child rule must include the green gradient"
    )


def test_render_sidebar_hides_radio_circle():
    """The native radio circle (red dot) must be hidden via CSS
    to prevent the visual inconsistency the user reported."""
    import inspect
    src = inspect.getsource(c.render_sidebar) + inspect.getsource(c._inject_css)
    # Look for the hide-radio-circle rule
    assert "opacity: 0 !important" in src, (
        "render_sidebar/_inject_css must include CSS to hide the native radio circle"
    )


def test_render_sidebar_syncs_radio_with_nav_page():
    """The radio's on_change callback must update st.session_state.nav_page,
    and the widget's value must be re-synced to nav_page when nav_page
    is set externally (e.g. by 'Lihat di Jobs' button)."""
    import inspect
    src = inspect.getsource(c.render_sidebar)
    # on_change callback
    assert "on_change" in src, "render_sidebar must register an on_change callback"
    # callback writes to nav_page
    assert "st.session_state.nav_page" in src, (
        "render_sidebar must reference st.session_state.nav_page"
    )
    # external sync guard
    assert "nav_radio" in src, (
        "render_sidebar must sync nav_radio with nav_page (sync guard)"
    )
