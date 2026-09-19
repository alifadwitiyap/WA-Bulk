"""WA-Bulk Streamlit entry point.

Runs the multi-page dashboard. The worker/scheduler runs as a separate process:
    python -m src.scheduler.run_worker
"""
from __future__ import annotations

from src.config.settings import load_settings
from src.ui import pages_dashboard, pages_settings, pages_setup, pages_upload
from src.ui.common import render_sidebar, set_up_page
from src.utils.logging import setup_logging


def main():
    # Initialize structured logging
    settings = load_settings()
    setup_logging(log_level=settings.log_level, log_file="logs/app.log")

    # Inject CSS styles for animations
    try:
        with open("src/ui/assets/animations.css", "r", encoding="utf-8") as f:
            css = f.read()
        st.markdown(f"<style>{css}</style>", unsafe_allow_html=True)
    except FileNotFoundError:
        pass

    set_up_page()
    page = render_sidebar()

    if page == "Setup":
        pages_setup.render()
    elif page == "Upload & Create Job":
        pages_upload.render()
    elif page == "Jobs":
        pages_dashboard.render_jobs()
    elif page == "Job Detail":
        pages_dashboard.render_job_detail()
    elif page == "Scheduler / Queue":
        pages_dashboard.render_scheduler()
    elif page == "Settings":
        pages_settings.render_settings()
    elif page == "Logs / Audit":
        pages_settings.render_audit()

    # Poin 5: footer kecil global di semua halaman
    import streamlit as st

    # Note: Streamlit's st.markdown sanitizes HTML by default.
    # The footer uses safe inline CSS and entity-encoded characters.
    st.markdown(
        """<div style="text-align:center; padding:18px 0 6px 0; color:#94A3B8; font-size:12px; border-top:1px solid #334155; margin-top:24px; font-family:'Inter',sans-serif; letter-spacing:0.01em;">
        Built 4 Life <span style="color:#DC2626;">&#9829;</span> &mdash; From real life needs to real life solutions.
        </div>""",
        unsafe_allow_html=True,
    )


if __name__ == "__main__":
    main()
