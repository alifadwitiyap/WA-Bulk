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

    st.markdown(
        """<div style="text-align:center; padding:16px 0 4px 0; color:#94a3b8; font-size:11px; border-top:1px solid #e2e8f0; margin-top:22px;">
        built 4 life <span style="font-size:13px;">🫶✨🚀</span> — WA-Bulk
        </div>""",
        unsafe_allow_html=True,
    )


if __name__ == "__main__":
    main()
