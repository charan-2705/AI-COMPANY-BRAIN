from fastapi import APIRouter, Depends, File, UploadFile, HTTPException
from fastapi.responses import JSONResponse

from app.core.security import require_admin
from app.document_loader import MAX_BYTES
from app.schemas.document import DocumentResponse
from app.services.upload_service import save_document

router = APIRouter(dependencies=[Depends(require_admin)])


class UploadLimit:
    """Cap multipart overhead as well as the file itself, even for streamed bodies."""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http" or scope["path"].rstrip("/") != "/api/upload":
            return await self.app(scope, receive, send)

        remaining = MAX_BYTES + 64 * 1024
        length = dict(scope["headers"]).get(b"content-length", b"0")
        if not length.isdigit() or len(length) > 12 or int(length) > remaining:
            return await JSONResponse({"detail": "Upload too large"}, 413)(scope, receive, send)

        async def limited_receive():
            nonlocal remaining
            message = await receive()
            remaining -= len(message.get("body", b""))
            if remaining < 0:
                raise HTTPException(413, "Upload too large")
            return message

        await self.app(scope, limited_receive, send)


@router.post("/", response_model=DocumentResponse)
def upload_file(file: UploadFile = File(...)):
    return save_document(file)
