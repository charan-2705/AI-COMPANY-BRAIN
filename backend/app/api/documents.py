from fastapi import APIRouter, Depends

from app.core.security import current_user, require_admin
from app.schemas.document import DocumentResponse
from app.services.upload_service import get_documents, delete_document

router = APIRouter()


@router.get("/", response_model=list[DocumentResponse], dependencies=[Depends(current_user)])
def list_documents():
    return get_documents()


@router.delete("/{document_id}", dependencies=[Depends(require_admin)])
def remove_document(document_id: int):
    return delete_document(document_id)
