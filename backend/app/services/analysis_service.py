from pathlib import Path

from app.analyzer.ast_analyzer import analyze_python_code
from app.analyzer.ast_diff import compare_file_pair, extract_structure
from app.analyzer.project_analyzer import analyze_project
from app.services.comparison_services import (
    calculate_file_hash,
    diff_text_lines,
    get_project_files
)


def resolve_stored_path(stored_path):
    """Resolve a version's stored_path to an absolute Path."""

    path = Path(stored_path)

    if not path.is_absolute():
        path = Path.cwd() / path

    return path


def analyze_version_directory(version_path):
    """Run cross-file project analysis on an extracted version."""

    project_dir = resolve_stored_path(version_path)

    if not project_dir.is_dir():
        raise ValueError(
            f"Version files not found at: {project_dir}"
        )

    return analyze_project(project_dir)


MAX_PREVIEW_SIZE = 512 * 1024  # 512 KB


def list_version_files(version_path):
    """List all files in an extracted version directory."""

    project_dir = resolve_stored_path(version_path)

    if not project_dir.is_dir():
        raise ValueError(
            f"Version files not found at: {project_dir}"
        )

    files = get_project_files(project_dir)

    return [
        {
            "path": rel_path,
            "size": path.stat().st_size,
            "is_python": rel_path.lower().endswith(".py"),
        }
        for rel_path, path in sorted(files.items())
    ]


def read_version_file(version_path, relative_file_path):
    """Read a file's content from a version directory (size-limited)."""

    project_dir = resolve_stored_path(version_path)

    if not project_dir.is_dir():
        raise ValueError(
            f"Version files not found at: {project_dir}"
        )

    target = (project_dir / relative_file_path).resolve()

    if not target.is_relative_to(project_dir.resolve()):
        raise ValueError("Invalid file path.")

    if not target.is_file():
        raise ValueError(f"File not found: {relative_file_path}")

    size = target.stat().st_size
    truncated = size > MAX_PREVIEW_SIZE

    raw = target.read_bytes()[:MAX_PREVIEW_SIZE]
    try:
        content = raw.decode("utf-8")
        is_text = True
    except UnicodeDecodeError:
        content = ""
        is_text = False

    return {
        "path": relative_file_path,
        "size": size,
        "truncated": truncated,
        "is_text": is_text,
        "content": content,
    }


def analyze_single_file(version_path, relative_file_path):
    """Run the single-file AST analyzer on one Python file inside a
    version directory."""

    project_dir = resolve_stored_path(version_path)

    if not project_dir.is_dir():
        raise ValueError(
            f"Version files not found at: {project_dir}"
        )

    # Prevent path traversal outside the version directory
    target = (project_dir / relative_file_path).resolve()

    if not target.is_relative_to(project_dir.resolve()):
        raise ValueError("Invalid file path.")

    if not target.is_file():
        raise ValueError(f"File not found: {relative_file_path}")

    if target.suffix.lower() != ".py":
        raise ValueError("Only Python (.py) files can be analyzed.")

    source = target.read_text(encoding="utf-8", errors="replace")

    return analyze_python_code(source)


def get_file_diff(version1_path, version2_path, relative_file_path):
    """Line-level diff of one file between two versions.

    Returns status, structured hunks (difflib), change stats, and
    both raw contents for the Monaco diff editor.
    """

    dir_v1 = resolve_stored_path(version1_path)
    dir_v2 = resolve_stored_path(version2_path)

    files_v1 = get_project_files(dir_v1)
    files_v2 = get_project_files(dir_v2)

    path_v1 = files_v1.get(relative_file_path)
    path_v2 = files_v2.get(relative_file_path)

    if path_v1 is None and path_v2 is None:
        raise ValueError(f"File not found in either version: {relative_file_path}")

    old_text = new_text = ""
    if path_v1 is not None:
        old_text = path_v1.read_text(encoding="utf-8", errors="replace")
    if path_v2 is not None:
        new_text = path_v2.read_text(encoding="utf-8", errors="replace")

    if path_v1 is None:
        status = "added"
    elif path_v2 is None:
        status = "deleted"
    elif old_text == new_text:
        status = "unchanged"
    else:
        status = "modified"

    diff = diff_text_lines(old_text, new_text)

    return {
        "file": relative_file_path,
        "status": status,
        "stats": diff["stats"],
        "hunks": diff["hunks"],
        "old_content": old_text,
        "new_content": new_text,
        "old_exists": path_v1 is not None,
        "new_exists": path_v2 is not None,
    }


def compare_versions_ast(version1_path, version2_path,
                         include_unchanged=False):
    """AST-level comparison of two project versions.

    Uses the existing SHA-256 file comparison to find changed files,
    then diffs the structure (functions, methods, classes) of every
    added/deleted/modified Python file.
    """

    files_v1 = get_project_files(version1_path)
    files_v2 = get_project_files(version2_path)

    all_paths = sorted(set(files_v1) | set(files_v2))

    file_results = {}
    non_python = {"added": [], "deleted": [], "modified": []}

    summary = {
        "python_files_added": 0,
        "python_files_deleted": 0,
        "python_files_modified": 0,
        "python_files_unchanged": 0,
        "python_files_error": 0,
        "functions_added": 0,
        "functions_deleted": 0,
        "functions_modified": 0,
        "methods_added": 0,
        "methods_deleted": 0,
        "methods_modified": 0,
        "classes_added": 0,
        "classes_deleted": 0,
        "classes_modified": 0
    }

    for rel_path in all_paths:

        path_v1 = files_v1.get(rel_path)
        path_v2 = files_v2.get(rel_path)

        is_python = rel_path.lower().endswith(".py")

        if path_v1 is not None and path_v2 is not None:
            status = (
                "unchanged"
                if calculate_file_hash(path_v1) == calculate_file_hash(path_v2)
                else "modified"
            )
        elif path_v2 is not None:
            status = "added"
        else:
            status = "deleted"

        # Non-Python files are only reported at file level
        if not is_python:
            if status != "unchanged":
                non_python[status].append(rel_path)
            continue

        if status == "unchanged":
            if include_unchanged:
                try:
                    source = path_v2.read_text(
                        encoding="utf-8", errors="replace"
                    )
                    structure = extract_structure(source)
                except (SyntaxError, OSError) as error:
                    file_results[rel_path] = {
                        "file": rel_path,
                        "status": "error",
                        "error": str(error)
                    }
                    summary["python_files_error"] += 1
                    continue

                file_results[rel_path] = {
                    "file": rel_path,
                    "status": "unchanged",
                    "module_level_changed": False,
                    "functions": {
                        "added": [], "deleted": [], "modified": [],
                        "unchanged": sorted(structure["functions"])
                    },
                    "methods": {
                        "added": [], "deleted": [], "modified": [],
                        "unchanged": sorted(structure["methods"])
                    },
                    "classes": {
                        "added": [], "deleted": [], "modified": [],
                        "unchanged": sorted(structure["classes"])
                    }
                }
            summary["python_files_unchanged"] += 1
            continue

        file_diff = compare_file_pair(path_v1, path_v2, rel_path)
        file_results[rel_path] = file_diff

        if file_diff["status"] == "error":
            summary["python_files_error"] += 1
            continue

        file_status = file_diff["status"]
        summary[f"python_files_{file_status}"] += 1

        for kind in ("functions", "methods"):
            for change in ("added", "deleted", "modified"):
                summary[f"{kind}_{change}"] += len(
                    file_diff[kind][change]
                )

        class_diff = file_diff["classes"]
        summary["classes_added"] += len(class_diff["added"])
        summary["classes_deleted"] += len(class_diff["deleted"])
        summary["classes_modified"] += len(class_diff["modified"])

    return {
        "summary": summary,
        "files": file_results,
        "non_python_files": non_python
    }
