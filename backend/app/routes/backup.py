"""Moving everything the reader keeps to another device."""
from fastapi import APIRouter, Response
from pydantic import BaseModel

from .. import backup

router = APIRouter(prefix="/api")


class Added(BaseModel):
    feeds: int
    words: int
    pages: int


@router.get("/backup")
def export() -> Response:
    return Response(
        backup.export(),
        media_type="application/json",
        headers={"Content-Disposition": 'attachment; filename="sos-my-feed-backup.json"'},
    )


@router.post("/backup", response_model=Added)
def restore(body: dict, settings: bool = False) -> dict:
    return backup.restore(body, settings)
