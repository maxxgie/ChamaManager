"""Report endpoints: PDF and Excel."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy.orm import Session

from server.api.deps import get_actor
from server.core.db import get_session
from server.reports import REPORT_NAMES, build_report, render_excel, render_pdf

router = APIRouter(prefix="/api/reports", tags=["reports"])


@router.get("/{name}")
def get_report(
    name: str,
    format: str = Query(default="pdf", pattern="^(pdf|excel)$"),
    member_id: int | None = Query(default=None),
    current=Depends(get_actor),
    session: Session = Depends(get_session),
):
    if name not in REPORT_NAMES:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "unknown report")
    try:
        report = build_report(session, current.group_id, name, member_id)
    except ValueError as e:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(e))

    if format == "excel":
        content = render_excel(report)
        media = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
        ext = "xlsx"
    else:
        content = render_pdf(report)
        media = "application/pdf"
        ext = "pdf"
    return Response(
        content=content,
        media_type=media,
        headers={"Content-Disposition": f'attachment; filename="{name}.{ext}"'},
    )


@router.get("")
def list_reports(current=Depends(get_actor)):
    return {"reports": REPORT_NAMES}