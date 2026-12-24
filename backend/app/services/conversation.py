
from datetime import datetime, timezone
from uuid import uuid4

from sqlalchemy.orm import Session

from app.db.models import Conversation, Message


class ConversationService:

    @staticmethod
    def create_conversation(db: Session, title: str = "New Chat"):
        conversation = Conversation(
            id=str(uuid4()),
            title=title
        )

        db.add(conversation)
        db.commit()
        db.refresh(conversation)

        return conversation

    @staticmethod
    def get_conversation(db: Session, conversation_id: str):
        return (
            db.query(Conversation)
            .filter(Conversation.id == conversation_id)
            .first()
        )

    @staticmethod
    def save_message(
        db: Session,
        conversation_id: str,
        role: str,
        content: str
    ):
        message = Message(
            id=str(uuid4()),
            conversation_id=conversation_id,
            role=role,
            content=content
        )

        db.add(message)

        conversation = ConversationService.get_conversation(
            db, conversation_id
        )

        if conversation:
            conversation.updated_at = datetime.now(timezone.utc)

        db.commit()
        db.refresh(message)

        return message

    @staticmethod
    def get_history(
        db: Session,
        conversation_id: str,
        limit: int = 20
    ):
        return (
            db.query(Message)
            .filter(Message.conversation_id == conversation_id)
            .order_by(Message.created_at.desc())
            .limit(limit)
            .all()[::-1]
        )


conversation_service = ConversationService()
