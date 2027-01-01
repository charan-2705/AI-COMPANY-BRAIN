from fastapi import APIRouter, Depends
from app.core.security import current_user
from app.schemas.chat import ChatRequest, ChatResponse
from app.services.chat_service import chat_with_ai

router = APIRouter(dependencies=[Depends(current_user)])

@router.post("/", response_model=ChatResponse)
def chat(request: ChatRequest):
    return chat_with_ai(request.question)
