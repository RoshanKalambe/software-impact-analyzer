
import logging
import shutil
import uuid

from pathlib import Path

from sqlalchemy import func
from sqlalchemy.orm import Session

from fastapi import (
    APIRouter,
    UploadFile,
    File,
    Form,
    Depends,
    HTTPException
)

from app.database import get_db
from app.models.project import Project
from app.models.project_version import ProjectVersion
from app.services.upload_service import process_project_zip
from app.services.comparison_services import compare_project_versions


# Configure logging
logger = logging.getLogger(__name__)


router = APIRouter(
    prefix="/projects",
    tags=["Projects"]
)


# --------------------------------------------------
# 0. List All Projects
# --------------------------------------------------

@router.get("")
def list_projects(db: Session = Depends(get_db)):

    projects = db.query(Project).order_by(
        Project.created_at.desc()
    ).all()

    result = []

    for project in projects:

        version_count = db.query(ProjectVersion).filter(
            ProjectVersion.project_id == project.id
        ).count()

        result.append({
            "project_id": project.id,
            "project_name": project.project_name,
            "original_filename": project.original_filename,
            "total_versions": version_count,
            "created_at": project.created_at
        })

    return {
        "total_projects": len(result),
        "projects": result
    }


# --------------------------------------------------
# 1. Upload New Project (Version 1)
# --------------------------------------------------

@router.post("/upload")
def upload_project(
    project_name: str = Form(...),
    file: UploadFile = File(...),
    db: Session = Depends(get_db)
):

    project_id = uuid.uuid4().hex

    if not project_name.strip():
        raise HTTPException(
            status_code=400,
            detail="Project name cannot be empty."
        )

    if not file.filename or Path(file.filename).suffix.lower() != ".zip":
        raise HTTPException(
            status_code=400,
            detail="Only ZIP files are supported."
        )

    project = Project(
        project_name=project_name.strip(),
        original_filename=file.filename,
        stored_path=f"uploads/project_{project_id}"
    )

    try:
        # Save project record temporarily
        db.add(project)
        db.flush()

        # Extract and process uploaded ZIP
        result = process_project_zip(
            file.file,
            project_id
        )

        # Create initial version (Version 1)
        version = ProjectVersion(
            project_id=project.id,
            version_number=1,
            original_filename=file.filename,
            stored_path=result["project_path"],
            total_files=result["total_files"],
            total_python_files=result["total_python_files"]
        )

        db.add(version)

        # Commit project and version together
        db.commit()

        db.refresh(project)
        db.refresh(version)

        return {
            "message": "Project uploaded successfully.",
            "project_id": project.id,
            "version_id": version.id,
            "version_number": version.version_number,
            "project_name": project.project_name,
            "original_filename": project.original_filename,
            "total_files": result["total_files"],
            "total_python_files": result["total_python_files"],
            "python_files": result["python_files"]
        }

    except ValueError as error:
        db.rollback()

        logger.warning("Project upload validation failed: %s", error)

        shutil.rmtree(
            f"uploads/project_{project_id}",
            ignore_errors=True
        )

        raise HTTPException(
            status_code=400,
            detail=str(error)
        )

    except Exception:
        db.rollback()

        logger.exception("Project upload failed")

        shutil.rmtree(
            f"uploads/project_{project_id}",
            ignore_errors=True
        )

        raise HTTPException(
            status_code=500,
            detail="Project upload failed. Check backend terminal."
        )

    finally:
        file.file.close()


# --------------------------------------------------
# 2. Upload New Version of Existing Project
# --------------------------------------------------

@router.post("/{project_id}/versions")
def upload_project_version(
    project_id: int,
    file: UploadFile = File(...),
    db: Session = Depends(get_db)
):

    try:
        # Check whether the project exists
        project = db.query(Project).filter(
            Project.id == project_id
        ).first()

        if not project:
            raise HTTPException(
                status_code=404,
                detail="Project not found."
            )

        # Validate ZIP filename
        if not file.filename or Path(file.filename).suffix.lower() != ".zip":
            raise HTTPException(
                status_code=400,
                detail="Only ZIP files are supported."
            )

        # Calculate the latest version number
        latest_version = db.query(
            func.max(ProjectVersion.version_number)
        ).filter(
            ProjectVersion.project_id == project_id
        ).scalar()

        next_version = (latest_version or 0) + 1

        # Generate a unique storage directory
        storage_id = uuid.uuid4().hex

        # Process uploaded ZIP
        result = process_project_zip(
            file.file,
            storage_id
        )

        # Create new version record
        version = ProjectVersion(
            project_id=project_id,
            version_number=next_version,
            original_filename=file.filename,
            stored_path=result["project_path"],
            total_files=result["total_files"],
            total_python_files=result["total_python_files"]
        )

        db.add(version)
        db.commit()
        db.refresh(version)

        return {
            "message": "Project version uploaded successfully.",
            "project_id": project_id,
            "version_id": version.id,
            "version_number": version.version_number,
            "project_name": project.project_name,
            "original_filename": version.original_filename,
            "total_files": version.total_files,
            "total_python_files": version.total_python_files,
            "python_files": result["python_files"]
        }

    except HTTPException:
        raise

    except ValueError as error:
        db.rollback()

        logger.warning("Version upload validation failed: %s", error)

        if "storage_id" in locals():
            shutil.rmtree(
                f"uploads/project_{storage_id}",
                ignore_errors=True
            )

        raise HTTPException(
            status_code=400,
            detail=str(error)
        )

    except Exception:
        db.rollback()

        logger.exception("Version upload failed")

        if "storage_id" in locals():
            shutil.rmtree(
                f"uploads/project_{storage_id}",
                ignore_errors=True
            )

        raise HTTPException(
            status_code=500,
            detail="Version upload failed. Check backend terminal."
        )

    finally:
        file.file.close()

# --------------------------------------------------
# 3. Get Project Version History
# --------------------------------------------------

@router.get("/{project_id}/versions")
def get_project_versions(
    project_id: int,
    db: Session = Depends(get_db)
):

    # Step 1: Check whether the project exists
    project = db.query(Project).filter(
        Project.id == project_id
    ).first()

    if not project:
        raise HTTPException(
            status_code=404,
            detail="Project not found."
        )

    # Step 2: Retrieve all versions of the project
    versions = db.query(ProjectVersion).filter(
        ProjectVersion.project_id == project_id
    ).order_by(
        ProjectVersion.version_number.asc()
    ).all()

    # Step 3: Prepare version history
    version_history = []

    for version in versions:

        version_history.append({
            "version_id": version.id,
            "version_number": version.version_number,
            "original_filename": version.original_filename,
            "total_files": version.total_files,
            "total_python_files": version.total_python_files,
            "created_at": version.created_at
        })

    # Step 4: Return version history
    return {
        "project_id": project.id,
        "project_name": project.project_name,
        "total_versions": len(versions),
        "versions": version_history
    }

# --------------------------------------------------
# 4. Compare Two Project Versions
# --------------------------------------------------

@router.get("/{project_id}/compare")
def compare_versions(
    project_id: int,
    version1_id: int,
    version2_id: int,
    db: Session = Depends(get_db)
):

    # Step 1: Verify project exists
    project = db.query(Project).filter(
        Project.id == project_id
    ).first()

    if not project:
        raise HTTPException(
            status_code=404,
            detail="Project not found."
        )

    # Step 2: Retrieve Version 1
    version1 = db.query(ProjectVersion).filter(
        ProjectVersion.id == version1_id,
        ProjectVersion.project_id == project_id
    ).first()

    if not version1:
        raise HTTPException(
            status_code=404,
            detail="Version 1 not found in this project."
        )

    # Step 3: Retrieve Version 2
    version2 = db.query(ProjectVersion).filter(
        ProjectVersion.id == version2_id,
        ProjectVersion.project_id == project_id
    ).first()

    if not version2:
        raise HTTPException(
            status_code=404,
            detail="Version 2 not found in this project."
        )

    # Step 4: Resolve storage paths
    version1_path = Path(version1.stored_path)
    version2_path = Path(version2.stored_path)

    if not version1_path.is_absolute():
        version1_path = Path.cwd() / version1_path

    if not version2_path.is_absolute():
        version2_path = Path.cwd() / version2_path

    # Step 5: Execute comparison engine
    try:
        comparison_result = compare_project_versions(
            version1_path,
            version2_path
        )

    except ValueError as error:
        raise HTTPException(
            status_code=400,
            detail=str(error)
        )

    # Step 6: Return comparison results
    return {
        "project_id": project.id,
        "project_name": project.project_name,

        "version_1": {
            "version_id": version1.id,
            "version_number": version1.version_number
        },

        "version_2": {
            "version_id": version2.id,
            "version_number": version2.version_number
        },

        "comparison": comparison_result
    }