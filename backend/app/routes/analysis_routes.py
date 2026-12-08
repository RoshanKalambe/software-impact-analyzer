import json
import logging

from sqlalchemy.orm import Session

from fastapi import (
    APIRouter,
    Depends,
    HTTPException
)

from app.database import get_db
from app.models.analysis_record import AnalysisRecord
from app.models.project import Project
from app.models.project_version import ProjectVersion
from app.services.analysis_service import (
    analyze_single_file,
    analyze_version_directory,
    compare_versions_ast,
    get_file_diff,
    list_version_files,
    read_version_file
)
from app.services.impact_service import analyze_impact


logger = logging.getLogger(__name__)


router = APIRouter(
    prefix="/projects",
    tags=["Analysis"]
)


def _get_project_and_version(
    project_id: int,
    version_id: int,
    db: Session
):
    """Verify the project exists and the version belongs to it."""

    project = db.query(Project).filter(
        Project.id == project_id
    ).first()

    if not project:
        raise HTTPException(
            status_code=404,
            detail="Project not found."
        )

    version = db.query(ProjectVersion).filter(
        ProjectVersion.id == version_id,
        ProjectVersion.project_id == project_id
    ).first()

    if not version:
        raise HTTPException(
            status_code=404,
            detail="Version not found in this project."
        )

    return project, version


# --------------------------------------------------
# 1. Analyze a Whole Project Version
# --------------------------------------------------

@router.post("/{project_id}/versions/{version_id}/analyze")
def analyze_project_version(
    project_id: int,
    version_id: int,
    db: Session = Depends(get_db)
):
    """Run cross-file AST analysis on an uploaded project version."""

    project, version = _get_project_and_version(
        project_id, version_id, db
    )

    try:
        analysis = analyze_version_directory(version.stored_path)

    except ValueError as error:
        raise HTTPException(
            status_code=400,
            detail=str(error)
        )

    except Exception:
        logger.exception("Project analysis failed")

        raise HTTPException(
            status_code=500,
            detail="Analysis failed. Check backend terminal."
        )

    return {
        "project_id": project.id,
        "project_name": project.project_name,
        "version_id": version.id,
        "version_number": version.version_number,
        "analysis": analysis
    }


# --------------------------------------------------
# 2. Analyze a Single Python File in a Version
# --------------------------------------------------

@router.get(
    "/{project_id}/versions/{version_id}"
    "/files/{file_path:path}/analysis"
)
def analyze_version_file(
    project_id: int,
    version_id: int,
    file_path: str,
    db: Session = Depends(get_db)
):
    """Run the single-file AST analyzer on one Python file."""

    project, version = _get_project_and_version(
        project_id, version_id, db
    )

    try:
        analysis = analyze_single_file(
            version.stored_path, file_path
        )

    except ValueError as error:
        raise HTTPException(
            status_code=400,
            detail=str(error)
        )

    except Exception:
        logger.exception("File analysis failed")

        raise HTTPException(
            status_code=500,
            detail="Analysis failed. Check backend terminal."
        )

    return {
        "project_id": project.id,
        "project_name": project.project_name,
        "version_id": version.id,
        "version_number": version.version_number,
        "file_path": file_path,
        "analysis": analysis
    }


# --------------------------------------------------
# 2b. List Files in a Version / Read File Content
# --------------------------------------------------

@router.get("/{project_id}/versions/{version_id}/files")
def list_version_files_endpoint(
    project_id: int,
    version_id: int,
    db: Session = Depends(get_db)
):
    """List all files in an uploaded project version."""

    project, version = _get_project_and_version(
        project_id, version_id, db
    )

    try:
        files = list_version_files(version.stored_path)

    except ValueError as error:
        raise HTTPException(
            status_code=400,
            detail=str(error)
        )

    return {
        "project_id": project.id,
        "version_id": version.id,
        "version_number": version.version_number,
        "files": files,
        "total": len(files)
    }


@router.get(
    "/{project_id}/versions/{version_id}"
    "/files/{file_path:path}/content"
)
def read_version_file_endpoint(
    project_id: int,
    version_id: int,
    file_path: str,
    db: Session = Depends(get_db)
):
    """Read a file's content from a version (for the file explorer)."""

    project, version = _get_project_and_version(
        project_id, version_id, db
    )

    try:
        result = read_version_file(version.stored_path, file_path)

    except ValueError as error:
        raise HTTPException(
            status_code=400,
            detail=str(error)
        )

    return {
        "project_id": project.id,
        "version_id": version.id,
        "version_number": version.version_number,
        **result
    }


# --------------------------------------------------
# 2c. Line-Level Diff of a Single File
# --------------------------------------------------

@router.get("/{project_id}/compare/file-diff")
def compare_file_diff_endpoint(
    project_id: int,
    version1_id: int,
    version2_id: int,
    file_path: str,
    db: Session = Depends(get_db)
):
    """Line-level diff of one file between two versions.

    Returns status, difflib hunks/stats, and both file contents
    for side-by-side rendering.
    """

    project1, version1 = _get_project_and_version(
        project_id, version1_id, db
    )
    project2, version2 = _get_project_and_version(
        project_id, version2_id, db
    )

    # file_path comes from get_project_files() keys — always relative,
    # but reject obvious traversal attempts anyway.
    normalized = file_path.replace("\\", "/").lstrip("/")
    if ".." in normalized.split("/"):
        raise HTTPException(
            status_code=400,
            detail="Invalid file path."
        )

    try:
        result = get_file_diff(
            version1.stored_path,
            version2.stored_path,
            normalized
        )

    except ValueError as error:
        raise HTTPException(
            status_code=400,
            detail=str(error)
        )

    except Exception:
        logger.exception("File diff failed")

        raise HTTPException(
            status_code=500,
            detail="File diff failed. Check backend terminal."
        )

    return {
        "project_id": project1.id,
        "version_1": {"version_id": version1.id, "version_number": version1.version_number},
        "version_2": {"version_id": version2.id, "version_number": version2.version_number},
        "diff": result
    }


# --------------------------------------------------
# 3. AST-Level Comparison of Two Versions
# --------------------------------------------------

@router.get("/{project_id}/compare/ast")
def compare_versions_ast_endpoint(
    project_id: int,
    version1_id: int,
    version2_id: int,
    include_unchanged: bool = False,
    db: Session = Depends(get_db)
):
    """Compare two versions at function/method/class-structure level.

    Uses SHA-256 file comparison to find changed files, then reports
    added/deleted/modified functions, methods and class structures
    inside each changed Python file.
    """

    project1, version1 = _get_project_and_version(
        project_id, version1_id, db
    )
    project2, version2 = _get_project_and_version(
        project_id, version2_id, db
    )

    try:
        result = compare_versions_ast(
            version1.stored_path,
            version2.stored_path,
            include_unchanged=include_unchanged
        )

    except ValueError as error:
        raise HTTPException(
            status_code=400,
            detail=str(error)
        )

    except Exception:
        logger.exception("AST comparison failed")

        raise HTTPException(
            status_code=500,
            detail="Comparison failed. Check backend terminal."
        )

    return {
        "project_id": project1.id,
        "project_name": project1.project_name,
        "version_1": {
            "version_id": version1.id,
            "version_number": version1.version_number
        },
        "version_2": {
            "version_id": version2.id,
            "version_number": version2.version_number
        },
        "comparison": result
    }


# --------------------------------------------------
# 4. Change Impact Analysis
# --------------------------------------------------

@router.get("/{project_id}/impact")
def get_impact_analysis(
    project_id: int,
    version1_id: int,
    version2_id: int,
    db: Session = Depends(get_db)
):
    """Analyze the impact of changes between two versions.

    Combines file comparison, AST-level entity diffing and
    cross-file dependency analysis to identify directly and
    indirectly affected components with explanations.
    """

    project1, version1 = _get_project_and_version(
        project_id, version1_id, db
    )
    project2, version2 = _get_project_and_version(
        project_id, version2_id, db
    )

    try:
        result = analyze_impact(
            version1.stored_path,
            version2.stored_path
        )

    except ValueError as error:
        raise HTTPException(
            status_code=400,
            detail=str(error)
        )

    except Exception:
        logger.exception("Impact analysis failed")

        raise HTTPException(
            status_code=500,
            detail="Impact analysis failed. Check backend terminal."
        )

    # Persist the analysis for history/reports (best-effort)
    try:
        prediction = result.get("prediction", {})
        summary = result.get("impact", {}).get("summary", {})
        db.add(AnalysisRecord(
            project_id=project_id,
            version_1_id=version1.id,
            version_2_id=version2.id,
            version_1_number=version1.version_number,
            version_2_number=version2.version_number,
            risk_score=prediction.get("risk_score"),
            risk_level=prediction.get("risk_level"),
            changed_entities=summary.get("changed_entities", 0),
            affected_total=summary.get("affected_total", 0),
            result_json=json.dumps(result)
        ))
        db.commit()
    except Exception:
        logger.exception("Failed to persist analysis record")
        db.rollback()

    return {
        "project_id": project1.id,
        "project_name": project1.project_name,
        "version_1": {
            "version_id": version1.id,
            "version_number": version1.version_number
        },
        "version_2": {
            "version_id": version2.id,
            "version_number": version2.version_number
        },
        "result": result
    }


# --------------------------------------------------
# 5. Dependency Graph of a Version
# --------------------------------------------------

@router.get("/{project_id}/versions/{version_id}/graph")
def get_dependency_graph(
    project_id: int,
    version_id: int,
    db: Session = Depends(get_db)
):
    """Return the dependency graph for a project version.

    Nodes: modules, classes, functions, methods.
    Edges: imports, defines, inherits, depends_on, calls, uses_class.
    """

    project, version = _get_project_and_version(
        project_id, version_id, db
    )

    try:
        analysis = analyze_version_directory(version.stored_path)

    except ValueError as error:
        raise HTTPException(
            status_code=400,
            detail=str(error)
        )

    except Exception:
        logger.exception("Graph generation failed")

        raise HTTPException(
            status_code=500,
            detail="Graph generation failed. Check backend terminal."
        )

    graph = analysis.get("graph", {"nodes": [], "edges": []})

    node_types = {}
    for node in graph["nodes"]:
        node_types[node["type"]] = node_types.get(node["type"], 0) + 1

    edge_types = {}
    for edge in graph["edges"]:
        edge_types[edge["type"]] = edge_types.get(edge["type"], 0) + 1

    return {
        "project_id": project.id,
        "project_name": project.project_name,
        "version_id": version.id,
        "version_number": version.version_number,
        "summary": {
            "total_nodes": len(graph["nodes"]),
            "total_edges": len(graph["edges"]),
            "node_types": node_types,
            "edge_types": edge_types
        },
        "graph": graph
    }


# --------------------------------------------------
# 6. Analysis History
# --------------------------------------------------

@router.get("/{project_id}/analyses")
def list_analysis_history(
    project_id: int,
    db: Session = Depends(get_db)
):
    """List persisted impact analyses for a project (newest first)."""

    project = db.query(Project).filter(
        Project.id == project_id
    ).first()

    if not project:
        raise HTTPException(
            status_code=404,
            detail="Project not found."
        )

    records = db.query(AnalysisRecord).filter(
        AnalysisRecord.project_id == project_id
    ).order_by(AnalysisRecord.created_at.desc()).all()

    return {
        "project_id": project.id,
        "project_name": project.project_name,
        "analyses": [
            {
                "id": r.id,
                "version_1_number": r.version_1_number,
                "version_2_number": r.version_2_number,
                "risk_score": r.risk_score,
                "risk_level": r.risk_level,
                "changed_entities": r.changed_entities,
                "affected_total": r.affected_total,
                "created_at": r.created_at.isoformat() if r.created_at else None,
            }
            for r in records
        ],
        "total": len(records)
    }


@router.get("/{project_id}/analyses/{analysis_id}")
def get_analysis_record(
    project_id: int,
    analysis_id: int,
    db: Session = Depends(get_db)
):
    """Return a stored analysis result for viewing/reporting."""

    record = db.query(AnalysisRecord).filter(
        AnalysisRecord.id == analysis_id,
        AnalysisRecord.project_id == project_id
    ).first()

    if not record:
        raise HTTPException(
            status_code=404,
            detail="Analysis record not found."
        )

    return {
        "id": record.id,
        "project_id": record.project_id,
        "version_1_id": record.version_1_id,
        "version_2_id": record.version_2_id,
        "version_1_number": record.version_1_number,
        "version_2_number": record.version_2_number,
        "risk_score": record.risk_score,
        "risk_level": record.risk_level,
        "changed_entities": record.changed_entities,
        "affected_total": record.affected_total,
        "created_at": record.created_at.isoformat() if record.created_at else None,
        "result": json.loads(record.result_json)
    }
