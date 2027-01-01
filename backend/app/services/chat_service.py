from app.services.rag_service import ask_rag

def chat_with_ai(question: str):
    return ask_rag(question)
