"""Moving everything the reader keeps to another device."""
from fastapi import APIRouter, Response

from .. import backup

router = APIRouter(prefix="/api")


@router.get("/backup")
def export() -> Response:
    return Response(
        backup.export(),
        media_type="application/json",
        headers={"Content-Disposition": 'attachment; filename="sos-my-feed-backup.json"'},
    )
