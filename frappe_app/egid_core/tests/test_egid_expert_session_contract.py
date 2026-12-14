"""Source-contract checks for the EGID-native expert scheduling port."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_expert_scheduling_is_mapped_to_egid_client_and_service_request():
    source = (ROOT / "api/v1/expert_sessions.py").read_text()
    schema = (ROOT / "egid_services/doctype/egid_expert_session/egid_expert_session.json").read_text()
    assert '"EGID Client"' in source
    assert '"EGID Service Request"' in source
    assert '"client_user"' in schema
    assert '"service_request"' in schema
    assert "requested_by != user" in source


def test_only_approved_experts_can_be_assigned_or_manage_availability():
    source = (ROOT / "api/v1/expert_sessions.py").read_text()
    profile = (ROOT / "egid_services/doctype/egid_expert_profile/egid_expert_profile.json").read_text()
    assert '"provider_user"' in profile
    assert '"approval_status": "Approved"' in source
    assert "def _approved_expert(user)" in source


def test_expert_session_transitions_and_overlap_are_enforced():
    source = (ROOT / "api/v1/expert_sessions.py").read_text()
    assert '"Requested": {"Proposed", "Confirmed", "Cancelled"}' in source
    assert "def _check_expert_conflict(" in source
    assert "scheduled_start < %(end)s AND scheduled_end > %(start)s" in source
    assert "if not doc.expert_user or not doc.expert_profile" in source


def test_experts_cannot_reassign_sessions_and_clients_cannot_manage_them():
    source = (ROOT / "api/v1/expert_sessions.py").read_text()
    assert "if not staff:" in source
    assert "إسناد الخبير أو تغييره من صلاحية فريق EGID فقط" in source
    assert "assigned_expert = EXPERT_ROLE in roles and doc.expert_user == user" in source


def test_availability_validates_weekday_time_and_date_ranges():
    source = (ROOT / "api/v1/expert_sessions.py").read_text()
    assert "def _validate_slot(values)" in source
    assert "get_time(values[\"end_time\"]) <= get_time(values[\"start_time\"])" in source
    assert "getdate(values[\"valid_until\"]) < getdate(values[\"valid_from\"])" in source


def test_meeting_urls_require_https():
    source = (ROOT / "api/v1/expert_sessions.py").read_text()
    assert 'parsed.scheme != "https"' in source
