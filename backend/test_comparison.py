import json
from pathlib import Path

from app.database import SessionLocal
from app.models.project_version import ProjectVersion
from app.services.comparison_services import compare_project_versions


db = SessionLocal()

try:

    # Step 1: Retrieve project versions
    versions = db.query(ProjectVersion).filter(
        ProjectVersion.project_id == 4
    ).order_by(
        ProjectVersion.version_number.asc()
    ).all()

    if len(versions) < 2:
        raise ValueError("At least two project versions are required.")

    # Step 2: Retrieve storage paths
    version1_path = Path(versions[0].stored_path).resolve()
    version2_path = Path(versions[1].stored_path).resolve()

    print("\nVERSION 1 PATH:")
    print(version1_path)

    print("\nVERSION 2 PATH:")
    print(version2_path)

    # Step 3: Verify directories
    if not version1_path.is_dir():
        raise ValueError(f"Version 1 directory not found: {version1_path}")

    if not version2_path.is_dir():
        raise ValueError(f"Version 2 directory not found: {version2_path}")

    print("\nBoth version directories verified successfully!")

    # Step 4: Compare versions
    result = compare_project_versions(
        version1_path,
        version2_path
    )

    # Step 5: Display results
    print("\n========== COMPARISON RESULTS ==========\n")

    print(json.dumps(result, indent=4))

    print("\n========== TEST COMPLETED ==========\n")

except Exception as error:

    print("\nCOMPARISON TEST FAILED:")
    print(str(error))

finally:
    db.close()