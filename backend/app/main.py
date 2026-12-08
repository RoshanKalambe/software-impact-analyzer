import json

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from app.database import Base, engine, SessionLocal
from app.models.project import Project
from app.models.project_version import ProjectVersion
from app.models.analysis_record import AnalysisRecord
from app.routes.project_routes import router as project_router
from app.routes.analysis_routes import router as analysis_router



app = FastAPI(
    title="Software Impact Analyzer",
    description="AI-Powered Software Change Impact Analysis and Prediction System",
    version="1.0.0"
)

Base.metadata.create_all(bind=engine)
app.include_router(project_router)
app.include_router(analysis_router)

# CORS Configuration
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/")
def home():
    return {
        "message": "Software Impact Analyzer Backend",
        "status": "Running",
        "version": "1.0.0"
    }


@app.get("/health")
def health_check():
    return {
        "status": "Healthy",
        "application": "Software Impact Analyzer"
    }

@app.get("/analyses")
def list_all_analyses():
    """List all persisted impact analyses across projects."""

    db = SessionLocal()
    try:
        rows = (
            db.query(AnalysisRecord, Project.project_name)
            .join(Project, Project.id == AnalysisRecord.project_id)
            .order_by(AnalysisRecord.created_at.desc())
            .all()
        )
        def _file_counts(record):
            """Extract added/modified/deleted/unchanged file counts from result_json."""
            counts = {"files_added": 0, "files_modified": 0, "files_deleted": 0, "files_unchanged": 0}
            try:
                result = json.loads(record.result_json or "{}")
                summary = result.get("file_comparison", {}).get("summary", {})
                counts["files_added"] = summary.get("python_files_added", 0)
                counts["files_modified"] = summary.get("python_files_modified", 0)
                counts["files_deleted"] = summary.get("python_files_deleted", 0)
                counts["files_unchanged"] = summary.get("python_files_unchanged", 0)
                non_py = result.get("file_comparison", {}).get("non_python_files", {})
                counts["files_added"] += len(non_py.get("added", []))
                counts["files_modified"] += len(non_py.get("modified", []))
                counts["files_deleted"] += len(non_py.get("deleted", []))
            except Exception:
                pass
            return counts

        return {
            "analyses": [
                {
                    "id": r.id,
                    "project_id": r.project_id,
                    "project_name": name,
                    "version_1_number": r.version_1_number,
                    "version_2_number": r.version_2_number,
                    "risk_score": r.risk_score,
                    "risk_level": r.risk_level,
                    "changed_entities": r.changed_entities,
                    "affected_total": r.affected_total,
                    **_file_counts(r),
                    "created_at": r.created_at.isoformat() if r.created_at else None,
                }
                for r, name in rows
            ],
            "total": len(rows)
        }
    finally:
        db.close()


@app.get("/db-health")
def database_health():
    try:
        with engine.connect() as connection:
            connection.execute(text("SELECT 1"))

        return {
            "status": "Connected",
            "database": "software_impact_analyzer"
        }

    except SQLAlchemyError as error:
        return {
            "status": "Disconnected",
            "error": str(error)
        }