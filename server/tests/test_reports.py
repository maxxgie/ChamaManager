"""Report tests: every report builds; PDF and Excel render non-empty bytes."""
import pytest

from server.reports import REPORT_NAMES, build_report, render_excel, render_pdf
from server.services.contributions import ContributionService


def _seed(session, group, member):
    ContributionService(session).record(group.id, member.id, 500_000, "2026-01",
                                        "CASH", created_by=1)
    session.commit()


@pytest.mark.parametrize("name", REPORT_NAMES)
def test_build_all_reports(session, group, member, name):
    _seed(session, group, member)
    kwargs = {"member_id": member.id} if name == "member_statement" else {}
    report = build_report(session, group.id, name, **kwargs)
    assert report.title
    assert isinstance(report.headers, list)


def test_render_pdf_bytes(session, group, member):
    _seed(session, group, member)
    report = build_report(session, group.id, "monthly_summary")
    data = render_pdf(report)
    assert data[:4] == b"%PDF"
    assert len(data) > 500


def test_render_excel_bytes(session, group, member):
    _seed(session, group, member)
    report = build_report(session, group.id, "cashbook")
    data = render_excel(report)
    # xlsx is a zip; starts with PK
    assert data[:2] == b"PK"
    assert len(data) > 100


def test_unknown_report_rejected(session, group):
    with pytest.raises(ValueError):
        build_report(session, group.id, "nope")