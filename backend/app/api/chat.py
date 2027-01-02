from fastapi import APIRouter, Depends

from app.core.database import get_db
from app.core.security import current_user
from app.schemas.chat import ChatRequest, ChatResponse
from app.services.chat_service import chat_with_ai, conversations, history

router = APIRouter()


@router.post("/", response_model=ChatResponse)
def chat(request: ChatRequest, user=Depends(current_user)):
    return chat_with_ai(request, user)


@router.get("/conversations")
def list_conversations(user=Depends(current_user), db=Depends(get_db)):
    return conversations(db, user)


@router.get("/conversations/{conversation_id}")
def get_history(conversation_id: str, user=Depends(current_user)):
    return history(user, conversation_id)
