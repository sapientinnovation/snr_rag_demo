
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.db.database import get_db
from app.services.gemini import gemini_service
from app.services.conversation import conversation_service


router = APIRouter(prefix="/api/v1/chat", tags=["Chat"])


class ChatRequest(BaseModel):
    message: str = Field(..., min_length=1, max_length=10000)
    conversation_id: Optional[str] = None


class ChatResponse(BaseModel):
    response: str
    model: str
    conversation_id: str


@router.post("/", response_model=ChatResponse)
async def chat(
    request: ChatRequest,
    db: Session = Depends(get_db)
):
    try:
        # Create a new conversation or retrieve an existing one
        if request.conversation_id:
            conversation = conversation_service.get_conversation(
                db, request.conversation_id
            )

            if not conversation:
                raise HTTPException(
                    status_code=404,
                    detail="Conversation not found."
                )
        else:
            conversation = conversation_service.create_conversation(
                db,
                title=request.message[:50]
            )

        conversation_id = conversation.id

        # Save the current user message
        conversation_service.save_message(
            db,
            conversation_id,
            "user",
            request.message
        )

        # Retrieve conversation history
        history = conversation_service.get_history(
            db,
            conversation_id,
            limit=20
        )

        # Build context for Gemini
        prompt = (
            "You are SAPIENT AI Agent, a helpful and intelligent AI assistant.\n"
            "Answer the user's questions clearly and accurately.\n"
            "Use the previous conversation messages as context.\n"
            "If the user refers to something discussed earlier, "
            "use the conversation history to understand the reference.\n\n"
            "Conversation history:\n"
        )

        for item in history:
            role = "User" if item.role == "user" else "Assistant"
            prompt += f"{role}: {item.content}\n"

        prompt += "\nAssistant:"

        # Generate Gemini response
        answer = gemini_service.generate_response(prompt)

        # Save AI response
        conversation_service.save_message(
            db,
            conversation_id,
            "assistant",
            answer
        )

        return ChatResponse(
            response=answer,
            model=gemini_service.model,
            conversation_id=conversation_id
        )

    except HTTPException:
        raise

    except Exception:
        db.rollback()
        raise HTTPException(
            status_code=502,
            detail="AI service is temporarily unavailable."
        )
