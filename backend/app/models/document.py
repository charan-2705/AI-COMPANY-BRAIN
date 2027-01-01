from sqlalchemy import Column, Integer, LargeBinary, String

from app.core.database import Base


class Document(Base):
    __tablename__ = "documents"

    id = Column(Integer, primary_key=True, index=True)
    filename = Column(String, nullable=False)
    filepath = Column(String, nullable=False)
    status = Column(String, default="Uploaded")


class FileCleanup(Base):
    """Durable work left by an interrupted upload or committed deletion."""

    __tablename__ = "document_file_cleanup"
    filename = Column(String, primary_key=True)


class SearchCache(Base):
    """One replaceable FAISS snapshot, committed with the document rows."""

    __tablename__ = "search_cache"
    id = Column(Integer, primary_key=True)
    manifest = Column(String, nullable=False)
    vectors = Column(LargeBinary, nullable=False)
    checksum = Column(String, nullable=False)
