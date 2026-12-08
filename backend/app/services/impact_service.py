from app.analyzer.impact_analyzer import compute_impact
from app.analyzer.project_analyzer import analyze_project
from app.analyzer.risk_predictor import predict_impact
from app.services.analysis_service import (
    compare_versions_ast,
    resolve_stored_path
)


def analyze_impact(version1_path, version2_path):
    """Run the full impact pipeline for two project versions:

    1. SHA-256 file comparison + AST-level entity diff
    2. Cross-file dependency analysis of BOTH versions
    3. Reverse-graph impact propagation
    """

    dir_v1 = resolve_stored_path(version1_path)
    dir_v2 = resolve_stored_path(version2_path)

    for label, directory in (("Version 1", dir_v1), ("Version 2", dir_v2)):
        if not directory.is_dir():
            raise ValueError(f"{label} files not found at: {directory}")

    ast_diff = compare_versions_ast(dir_v1, dir_v2)
    analysis_v1 = analyze_project(dir_v1)
    analysis_v2 = analyze_project(dir_v2)

    impact = compute_impact(ast_diff, analysis_v1, analysis_v2)
    prediction = predict_impact(impact, analysis_v2, ast_diff)

    return {
        "file_comparison": {
            "summary": ast_diff["summary"],
            "non_python_files": ast_diff["non_python_files"]
        },
        "ast_changes": {
            "summary": ast_diff["summary"],
            "files": ast_diff["files"]
        },
        "impact": impact,
        "prediction": prediction
    }
