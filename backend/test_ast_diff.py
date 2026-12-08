"""Tests for AST-level change detection (ast_diff + compare_versions_ast)."""

import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

from app.analyzer.ast_diff import extract_structure
from app.services.analysis_service import compare_versions_ast


V1 = {
    "database.py": '''
class Database:
    host = "localhost"
    port = 3306

    def connect(self):
        return "connected"

    def query(self, sql):
        return []
''',
    "user_service.py": '''
class UserService:
    def __init__(self, db):
        self.db = db

    def get_user(self):
        return self.db.query("users")

    def delete_user(self):
        pass

class Helper:
    def old_method(self):
        return 1

def top_level():
    return "v1"
''',
    "utils.py": '''
VERSION = 1

def helper():
    return 1

def unused():
    pass
''',
    "legacy.py": '''
def old_feature():
    return True
''',
    "notes.txt": "version 1 notes",
}

V2 = {
    "database.py": '''
class Database:
    host = "localhost"
    port = 3307

    def connect(self):
        return "connected-v2"

    def query(self, sql):
        return []

    def new_method(self):
        return "new"

class Audit:
    def log(self):
        pass
''',
    "user_service.py": '''
class UserService:
    def __init__(self, db):
        self.db = db

    def get_user(self):
        return self.db.query("users-v2")

    def delete_user(self):
        pass

class Helper:
    def new_method(self):
        return 2

def top_level():
    return "v1"

def added_function():
    return "new"
''',
    "utils.py": '''
VERSION = 2

def helper():
    return 2
''',
    "brand_new.py": '''
def fresh():
    return 0
''',
    "notes.txt": "version 2 notes",
}


def build(root, files):
    for rel, content in files.items():
        path = root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content)


def check(name, condition, detail=""):
    status = "PASS" if condition else "FAIL"
    print(f"[{status}] {name}" + (f" -- {detail}" if detail and not condition else ""))
    return condition


def main():
    tmp = tempfile.TemporaryDirectory()
    try:
        root = Path(tmp.name)
        v1 = root / "v1"
        v2 = root / "v2"
        v1.mkdir()
        v2.mkdir()
        build(v1, V1)
        build(v2, V2)

        result = compare_versions_ast(v1, v2, include_unchanged=True)
    finally:
        tmp.cleanup()

    ok = True
    s = result["summary"]
    files = result["files"]

    # ---------- file-level statuses ----------
    ok &= check("database.py modified", files["database.py"]["status"] == "modified")
    ok &= check("user_service.py modified", files["user_service.py"]["status"] == "modified")
    ok &= check("utils.py modified", files["utils.py"]["status"] == "modified")
    ok &= check("brand_new.py added", files["brand_new.py"]["status"] == "added")
    ok &= check("legacy.py deleted", files["legacy.py"]["status"] == "deleted")

    # ---------- summary counts ----------
    ok &= check("3 modified py files", s["python_files_modified"] == 3, str(s))
    ok &= check("1 added py file", s["python_files_added"] == 1, str(s))
    ok &= check("1 deleted py file", s["python_files_deleted"] == 1, str(s))

    # ---------- database.py ----------
    db = files["database.py"]
    ok &= check(
        "Database.connect modified",
        db["methods"]["modified"] == ["Database.connect"],
        str(db["methods"])
    )
    ok &= check(
        "Database.query unchanged",
        db["methods"]["unchanged"] == ["Database.query"],
        str(db["methods"])
    )
    ok &= check(
        "Database.new_method added",
        "Database.new_method" in db["methods"]["added"],
        str(db["methods"])
    )
    ok &= check(
        "Audit class added",
        db["classes"]["added"] == ["Audit"],
        str(db["classes"])
    )
    ok &= check(
        "Database class structure modified (attr + methods)",
        any(c["class"] == "Database" for c in db["classes"]["modified"]),
        str(db["classes"]["modified"])
    )
    db_mod = next(c for c in db["classes"]["modified"] if c["class"] == "Database")
    ok &= check(
        "Database.port attribute modified",
        db_mod["attributes_modified"] == ["port"],
        str(db_mod)
    )
    ok &= check(
        "Database.host attribute unchanged (not listed)",
        "host" not in db_mod["attributes_modified"]
        and "host" not in db_mod["attributes_added"]
        and "host" not in db_mod["attributes_removed"],
    )
    ok &= check(
        "Database class methods diff includes new_method",
        "new_method" in db_mod["methods_added"],
        str(db_mod)
    )

    # ---------- user_service.py ----------
    us = files["user_service.py"]
    ok &= check(
        "UserService.get_user modified",
        "UserService.get_user" in us["methods"]["modified"],
        str(us["methods"])
    )
    ok &= check(
        "UserService.delete_user unchanged",
        "UserService.delete_user" in us["methods"]["unchanged"],
        str(us["methods"])
    )
    ok &= check(
        "Helper.old_method deleted / new_method added",
        "Helper.old_method" in us["methods"]["deleted"]
        and "Helper.new_method" in us["methods"]["added"],
        str(us["methods"])
    )
    ok &= check(
        "top_level function unchanged",
        "top_level" in us["functions"]["unchanged"],
        str(us["functions"])
    )
    ok &= check(
        "added_function added",
        us["functions"]["added"] == ["added_function"],
        str(us["functions"])
    )
    ok &= check(
        "no functions deleted in user_service",
        us["functions"]["deleted"] == [],
        str(us["functions"])
    )

    # ---------- utils.py ----------
    ut = files["utils.py"]
    ok &= check(
        "helper modified, unused deleted",
        ut["functions"]["modified"] == ["helper"]
        and ut["functions"]["deleted"] == ["unused"],
        str(ut["functions"])
    )

    # ---------- added / deleted files ----------
    ok &= check(
        "brand_new.fresh reported added",
        files["brand_new.py"]["functions"]["added"] == ["fresh"],
        str(files["brand_new.py"])
    )
    ok &= check(
        "legacy.old_feature reported deleted",
        files["legacy.py"]["functions"]["deleted"] == ["old_feature"],
        str(files["legacy.py"])
    )

    # ---------- module-level change detection ----------
    ok &= check(
        "utils.py module_level_changed (VERSION = 1 -> 2)",
        ut["module_level_changed"] is True,
        str(ut.get("module_level_changed"))
    )
    ok &= check(
        "database.py module_level_changed False (only defs changed)",
        db["module_level_changed"] is False,
    )

    # ---------- non-python files ----------
    ok &= check(
        "notes.txt reported as non-python modified",
        result["non_python_files"]["modified"] == ["notes.txt"],
        str(result["non_python_files"])
    )

    # ---------- formatting-only change is NOT a modification ----------
    src_a = "def f():\n    return 1\n"
    src_b = "def f():\n    return 1\n\n\n"
    ok &= check(
        "whitespace-only change produces no entity diffs",
        extract_structure(src_a) == extract_structure(src_b),
    )

    print()
    print("RESULT:", "ALL PASS" if ok else "FAILURES PRESENT")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
