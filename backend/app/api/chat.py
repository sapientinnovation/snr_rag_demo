from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.db.database import get_db
from app.services.gemini import gemini_service
from app.services.conversation import conversation_service
from app.services.rag import snr_rag_service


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
        # Create a new conversation or retrieve an existing one.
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

        # Save the current user message.
        conversation_service.save_message(
            db,
            conversation_id,
            "user",
            request.message
        )

        # Retrieve conversation history.
        history = conversation_service.get_history(
            db,
            conversation_id,
            limit=20
        )

        # Retrieve relevant SNR Electronics knowledge for this question.
        # An empty result is valid: general chat continues without SNR context.
        snr_context = snr_rag_service.build_context(request.message)

        prompt = (
            "You are SAPIENT AI Agent, a helpful assistant.\n"
            "Use conversation history to understand follow-up questions.\n"
            "You may answer general questions normally.\n\n"
            "SNR ELECTRONICS KNOWLEDGE RULES:\n"
            "- When answering about SNR Electronics, its products, company, "
            "specifications, contacts, or quotations, use the retrieved "
            "knowledge excerpts below as the factual source.\n"
            "- Do not invent or assume HP range, voltage, phase, protection, "
            "material, price, stock, warranty, delivery time, or other product "
            "specifications. If the source does not state a detail, say it is "
            "not available in the published information and suggest confirming "
            "with SNR Electronics.\n"
            "- If retrieved information contains conflicting specifications, "
            "explain the conflict and say SNR must confirm the correct value.\n"
            "- For technical product selection, ask for pump phase, motor HP, "
            "pump type, supply voltage, and required functions when relevant.\n"
            "- Route quotation requests by collecting model/product, quantity, "
            "application, buyer name, phone or email, and location. Do not quote "
            "a price unless it appears in verified retrieved information.\n"
            "- Refer installation, wiring, fault diagnosis, and safety-critical "
            "electrical work to a qualified technician. Never instruct anyone "
            "to work on live electrical equipment.\n"
            "- Keep answers clear and distinguish published facts from details "
            "that require confirmation.\n\n"
            "Conversation history:\n"
        )

        for item in history:
            role = "User" if item.role == "user" else "Assistant"
            prompt += f"{role}: {item.content}\n"

        if snr_context:
            prompt += (
                "\nRetrieved SNR Electronics knowledge excerpts "
                "(use only when relevant):\n"
                f"{snr_context}\n"
            )
        else:
            prompt += (
                "\nNo relevant SNR Electronics knowledge excerpts were found "
                "for the latest question. Do not claim the knowledge base "
                "contains an answer that was not retrieved.\n"
            )

        prompt += "\nAssistant:"

        # Generate Gemini response using conversation history and retrieved context.
        answer = gemini_service.generate_response(prompt)

        # Save AI response.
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
