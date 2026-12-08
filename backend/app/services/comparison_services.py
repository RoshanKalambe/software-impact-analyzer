import difflib
import hashlib
from pathlib import Path

def calculate_file_hash(file_path):

    sha256 = hashlib.sha256()

    with open(file_path, "rb") as file:

        while True:

            chunk = file.read(1024 * 1024)

            if not chunk:
                break

            sha256.update(chunk)

    return sha256.hexdigest()


def get_project_files(project_path):

    project_dir = Path(project_path)

    if not project_dir.exists() or not project_dir.is_dir():
        raise ValueError(
            f"Project directory does not exist: {project_path}"
        )

    project_files = {}

    for file_path in project_dir.rglob("*"):

        if file_path.is_symlink():
            raise ValueError(
                f"Symbolic links are not supported: {file_path}"
            )

        if file_path.is_file():

            relative_path = file_path.relative_to(
                project_dir
            ).as_posix()

            project_files[relative_path] = file_path

    return project_files


def compare_project_versions(version1_path, version2_path):

    # Retrieve files from both versions
    version1_files = get_project_files(version1_path)

    version2_files = get_project_files(version2_path)

    # Identify file paths
    version1_set = set(version1_files.keys())

    version2_set = set(version2_files.keys())

    # Initialize change categories
    added_files = []
    deleted_files = []
    modified_files = []
    unchanged_files = []

    # Identify added files
    for file_path in sorted(version2_set - version1_set):

        added_files.append(file_path)

    # Identify deleted files
    for file_path in sorted(version1_set - version2_set):

        deleted_files.append(file_path)

    # Compare files existing in both versions
    common_files = sorted(version1_set & version2_set)

    for file_path in common_files:

        hash_version1 = calculate_file_hash(
            version1_files[file_path]
        )

        hash_version2 = calculate_file_hash(
            version2_files[file_path]
        )

        if hash_version1 != hash_version2:

            modified_files.append(file_path)

        else:

            unchanged_files.append(file_path)

    # Calculate summary
    summary = {
        "total_files_version_1": len(version1_files),
        "total_files_version_2": len(version2_files),
        "added": len(added_files),
        "deleted": len(deleted_files),
        "modified": len(modified_files),
        "unchanged": len(unchanged_files)
    }

    # Return comparison results
    return {
        "summary": summary,
        "added_files": added_files,
        "deleted_files": deleted_files,
        "modified_files": modified_files,
        "unchanged_files": unchanged_files
    }


def diff_text_lines(old_text, new_text):
    """Line-level diff between two texts using difflib.

    Returns structured hunks plus change statistics. Each hunk has a
    type (equal/insert/delete/replace) and 1-based line ranges plus
    the actual lines on each side.
    """

    old_lines = old_text.splitlines()
    new_lines = new_text.splitlines()

    matcher = difflib.SequenceMatcher(
        None, old_lines, new_lines, autojunk=False
    )

    hunks = []
    stats = {"added": 0, "removed": 0, "changed": 0}

    for tag, i1, i2, j1, j2 in matcher.get_opcodes():

        if tag == "equal":
            hunks.append({
                "type": "equal",
                "old_start": i1 + 1, "old_end": i2,
                "new_start": j1 + 1, "new_end": j2,
                "old_lines": old_lines[i1:i2],
                "new_lines": new_lines[j1:j2],
            })
            continue

        if tag == "insert":
            stats["added"] += j2 - j1
            htype = "insert"
        elif tag == "delete":
            stats["removed"] += i2 - i1
            htype = "delete"
        else:  # replace
            stats["changed"] += max(i2 - i1, j2 - j1)
            htype = "replace"

        hunks.append({
            "type": htype,
            "old_start": i1 + 1, "old_end": i2,
            "new_start": j1 + 1, "new_end": j2,
            "old_lines": old_lines[i1:i2],
            "new_lines": new_lines[j1:j2],
        })

    return {"hunks": hunks, "stats": stats}