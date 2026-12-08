from sqlalchemy import Column, Integer, String, Text, DateTime, ForeignKey, Float
from sqlalchemy.sql import func

from app.database import Base


class AnalysisRecord(Base):
    """A persisted impact-analysis result for history/reports."""

    __tablename__ = "analysis_records"

    id = Column(Integer, primary_key=True, index=True)

    project_id = Column(
        Integer,
        ForeignKey("projects.id"),
        nullable=False,
        index=True
    )

    version_1_id = Column(Integer, nullable=False)
    version_2_id = Column(Integer, nullable=False)

    version_1_number = Column(Integer, nullable=False)
    version_2_number = Column(Integer, nullable=False)

    risk_score = Column(Float, nullable=True)
    risk_level = Column(String(20), nullable=True)

    changed_entities = Column(Integer, default=0)
    affected_total = Column(Integer, default=0)

    result_json = Column(Text, nullable=False)

    created_at = Column(
        DateTime(timezone=True),
        server_default=func.now()
    )
