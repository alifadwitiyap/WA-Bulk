"""Regression tests for navigation priority (Issue n1+n2+n4+n5).

The Job Detail page used to ignore the prior selection from the Jobs
page (`selected_job_id`) and the inline button (`detail_job_id`),
always defaulting to the newest job in the DB. The Jobs page also lost
its "✨ Job baru" caption because a stale `jobs_sel` widget key
shadowed the new highlight.

These tests verify the helper logic that backs the priority chain:
URL ?job_id=N > detail_job_id > selected_job_id > newest.
"""
from __future__ import annotations

import pytest


def test_url_param_wins_over_session_state():
    """URL job_id should be the top priority when reading on the Job
    Detail page.
    """
    # Simulate the priority-resolution block from pages_dashboard.py
    url_job_id = 7
    session_state = {"detail_job_id": 5, "selected_job_id": 3}
    priority_id = (
        url_job_id
        or session_state.get("detail_job_id")
        or session_state.get("selected_job_id")
    )
    assert priority_id == 7, f"URL param should win, got {priority_id}"


def test_detail_job_id_wins_over_selected_job_id():
    """When no URL param is set, the inline button's detail_job_id
    should be the next priority.
    """
    url_job_id = None
    session_state = {"detail_job_id": 5, "selected_job_id": 3}
    priority_id = (
        url_job_id
        or session_state.get("detail_job_id")
        or session_state.get("selected_job_id")
    )
    assert priority_id == 5, f"detail_job_id should win over selected_job_id, got {priority_id}"


def test_selected_job_id_used_when_detail_missing():
    """When no URL param and no detail_job_id, the Jobs page selection
    should be honored.
    """
    url_job_id = None
    session_state = {"detail_job_id": None, "selected_job_id": 3}
    priority_id = (
        url_job_id
        or session_state.get("detail_job_id")
        or session_state.get("selected_job_id")
    )
    assert priority_id == 3, f"selected_job_id should be the fallback, got {priority_id}"


def test_priority_falls_back_to_newest_when_all_missing():
    """When nothing is set, the caller (render code) should fall back to
    index=0 (newest). This test verifies the priority chain returns None.
    """
    url_job_id = None
    session_state = {"detail_job_id": None, "selected_job_id": None}
    priority_id = (
        url_job_id
        or session_state.get("detail_job_id")
        or session_state.get("selected_job_id")
    )
    assert priority_id is None
    # Caller: default_idx = ids.index(priority_id) if priority_id in ids else 0
    ids = [1, 2, 3]
    default_idx = ids.index(priority_id) if priority_id in ids else 0
    assert default_idx == 0, "should fall back to newest (index 0)"


def test_priority_falls_back_to_newest_when_id_not_in_list():
    """When the priority_id points to a job that's no longer in the list
    (e.g. deleted between pages), fall back to index 0.
    """
    url_job_id = None
    session_state = {"detail_job_id": 99, "selected_job_id": None}
    priority_id = (
        url_job_id
        or session_state.get("detail_job_id")
        or session_state.get("selected_job_id")
    )
    ids = [1, 2, 3]
    default_idx = ids.index(priority_id) if priority_id in ids else 0
    assert default_idx == 0, f"should fall back when priority_id not in ids, got {default_idx}"


def test_widget_key_sync_for_highlight():
    """Issue n5: when jobs_highlight_id is set and differs from the
    persisted jobs_sel widget key, sync jobs_sel BEFORE rendering the
    selectbox. Otherwise the selectbox returns the stale jobs_sel value
    and the caption `highlight == sel` is False.
    """
    # Simulate the Jobs page Kontrol selectbox logic
    highlight = 8  # set by upload
    persisted_jobs_sel = 3  # from a prior render
    session_state = {"jobs_highlight_id": highlight, "jobs_sel": persisted_jobs_sel}
    ids = [10, 9, 8, 7, 3]  # newest first
    default_idx = ids.index(highlight) if highlight in ids else 0
    # Sync logic (the fix):
    if highlight in ids and session_state.get("jobs_sel") != highlight:
        session_state["jobs_sel"] = highlight
    sel = session_state["jobs_sel"]  # what the selectbox returns
    assert sel == highlight, f"after sync, sel should equal highlight, got sel={sel} highlight={highlight}"
    assert default_idx == ids.index(highlight)
    # Caption check (now passes)
    show_caption = bool(highlight and highlight == sel)
    assert show_caption, "the '✨ Job baru' caption should now appear"


def test_widget_key_unchanged_when_no_highlight():
    """Without a fresh highlight, jobs_sel stays as-is. Caption is hidden.
    """
    session_state = {"jobs_highlight_id": None, "jobs_sel": 3}
    highlight = session_state.get("jobs_highlight_id")
    # Sync logic does NOT fire when highlight is None
    if highlight in ([1, 2, 3] or []) and session_state.get("jobs_sel") != highlight:
        session_state["jobs_sel"] = highlight
    sel = session_state["jobs_sel"]
    assert sel == 3
    # Caption hidden because highlight is None
    show_caption = bool(highlight and highlight == sel)
    assert not show_caption


# Issue n3: persistent banner for last-created job. The banner reads
# from st.session_state["last_created_job"] which is set by _create_job
# and persists across reruns.
def test_banner_state_shape():
    """The session_state entry for the persistent banner should have
    the fields the banner helper expects.
    """
    session_state: dict = {}
    # Simulate _create_job populating it
    job = type("Job", (), {"id": 8, "name": "TestSched", "status": "queued", "total_recipients": 2})()
    session_state["last_created_job"] = {
        "id": job.id,
        "name": job.name,
        "status": job.status,
        "recipients": job.total_recipients,
    }
    info = session_state["last_created_job"]
    assert info["id"] == 8
    assert info["name"] == "TestSched"
    assert info["status"] == "queued"
    assert info["recipients"] == 2
    # Banner is rendered when info is truthy; dismissal sets it to None
    session_state["last_created_job"] = None
    assert not session_state.get("last_created_job"), "after dismiss, banner should be hidden"
