from sqlalchemy import JSON, Column, DateTime, Float, ForeignKey, Integer, String, func

from app.core.database import Base


class Chat(Base):
    __tablename__ = "chats"

    id = Column(Integer, primary_key=True, index=True)
    question = Column(String, nullable=False)
    answer = Column(String, nullable=False)


# Legacy chats have no verifiable owner. Never assign them to a new session.
class Turn(Base):
    __tablename__ = "chat_turns"

    id = Column(Integer, primary_key=True)
    owner = Column(Integer, nullable=False, index=True)
    email = Column(String, nullable=False)
    conversation_id = Column(String, nullable=False, index=True)
    question = Column(String, nullable=False)
    answer = Column(String, nullable=False)
    citations = Column(JSON, nullable=False)
    dependencies = Column(JSON, nullable=False)


class TurnTiming(Base):
    __tablename__ = "chat_timings"

    turn_id = Column(Integer, ForeignKey("chat_turns.id"), primary_key=True)
    completed = Column(DateTime, nullable=False, server_default=func.current_timestamp())
    elapsed_ms = Column(Float, nullable=False)
