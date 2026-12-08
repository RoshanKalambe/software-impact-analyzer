from sqlalchemy import Column, Integer, String, DateTime, ForeignKey
from sqlalchemy.sql import func

from app.database import Base


class ProjectVersion(Base):

    __tablename__ = "project_versions"

    id = Column(Integer, primary_key=True, index=True)

    project_id = Column(
        Integer,
        ForeignKey("projects.id"),
        nullable=False,
        index=True
    )

    version_number = Column(Integer, nullable=False)

    original_filename = Column(String(255), nullable=False)

    stored_path = Column(String(500), nullable=False)

    total_files = Column(Integer, default=0)

    total_python_files = Column(Integer, default=0)

    created_at = Column(
        DateTime(timezone=True),
        server_default=func.now()
    )