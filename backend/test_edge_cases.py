"""Edge-case and robustness tests for the analysis pipeline."""

import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

from app.analyzer.project_analyzer import analyze_project
from app.analyzer.impact_analyzer import compute_impact
from app.analyzer.risk_predictor import predict_impact
from app.services.analysis_service import (
    analyze_single_file,
    analyze_version_directory,
    compare_versions_ast,
)


def check(name, condition, detail=""):
    status = "PASS" if condition else "FAIL"
    print(f"[{status}] {name}" + (f" -- {detail}" if detail and not condition else ""))
    return condition


def write(root, rel, content):
    path = root / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content)


def main():
    ok = True
    tmp = tempfile.TemporaryDirectory()
    try:
        root = Path(tmp.name)

        # ---------- 1. empty directory ----------
        empty = root / "empty"
        empty.mkdir()
        res = analyze_project(empty)
        ok &= check("empty dir: no crash, 0 files",
                    res["total_python_files"] == 0
                    and res["analyzed_files"] == 0)

        # ---------- 2. non-Python only ----------
        nonpy = root / "nonpy"
        nonpy.mkdir()
        write(nonpy, "readme.txt", "hello")
        write(nonpy, "data.json", "{}")
        res = analyze_project(nonpy)
        ok &= check("non-python dir: 0 python files",
                    res["total_python_files"] == 0)

        # ---------- 3. syntax error mixed with good file ----------
        mixed = root / "mixed"
        mixed.mkdir()
        write(mixed, "good.py", "def ok():\n    return 1\n")
        write(mixed, "bad.py", "def broken(:\n    pass\n")
        res = analyze_project(mixed)
        ok &= check("syntax error: good file still analyzed",
                    res["analyzed_files"] == 1
                    and "good" in res["modules"])
        ok &= check("syntax error: bad file recorded",
                    res["modules"]["bad"].get("error") is not None,
                    str(res["modules"].get("bad")))

        # ---------- 4. AST diff with syntax error in v2 ----------
        v1 = root / "d1"
        v2 = root / "d2"
        v1.mkdir(); v2.mkdir()
        write(v1, "a.py", "def f():\n    return 1\n")
        write(v2, "a.py", "def f(:\n")
        write(v2, "b.py", "def g():\n    return 2\n")
        diff = compare_versions_ast(v1, v2)
        ok &= check("diff: syntax-error file -> status error",
                    diff["files"]["a.py"]["status"] == "error",
                    str(diff["files"].get("a.py")))
        ok &= check("diff: added file still detected",
                    diff["files"]["b.py"]["status"] == "added")

        # ---------- 5. impact on identical versions ----------
        same = root / "same"
        same.mkdir()
        write(same, "m.py", "def work():\n    return 1\n")
        d = compare_versions_ast(same, same)
        a1 = analyze_project(same)
        a2 = analyze_project(same)
        imp = compute_impact(d, a1, a2)
        pred = predict_impact(imp, a2, d)
        ok &= check("identical versions: no affected, Low risk",
                    imp["summary"]["affected_total"] == 0
                    and pred["risk_level"] == "Low")

        # ---------- 6. missing version directory ----------
        try:
            analyze_version_directory(root / "does_not_exist")
            ok &= check("missing dir raises ValueError", False)
        except ValueError:
            ok &= check("missing dir raises ValueError", True)

        # ---------- 7. single-file analysis errors ----------
        try:
            analyze_single_file(same, "nope.py")
            ok &= check("missing file raises ValueError", False)
        except ValueError:
            ok &= check("missing file raises ValueError", True)

        # ---------- 8. __init__.py module naming ----------
        pkg = root / "pkgtest"
        pkg.mkdir()
        write(pkg, "__init__.py", "")
        write(pkg, "mod.py", "X = 1\n")
        res = analyze_project(pkg)
        # Module names are relative to the project root: a root-level
        # __init__.py maps to "__init__" and mod.py to "mod".
        ok &= check("root __init__.py handled",
                    "__init__" in res["modules"]
                    and "mod" in res["modules"],
                    str(list(res["modules"])))

        # ---------- 9. performance smoke test ----------
        big = root / "big"
        big.mkdir()
        t0 = time.time()
        for i in range(40):
            funcs = "\n".join(
                f"def f{i}_{j}(x):\n    return x + {j}\n"
                for j in range(5)
            )
            calls = "\n".join(
                f"    f{i}_{j}(x)" for j in range(5)
            )
            write(big, f"mod{i}.py",
                  f"def orchestrate{i}(x):\n{calls}\n    return x\n\n{funcs}")
        gen_time = time.time() - t0

        t0 = time.time()
        big_res = analyze_project(big)
        analyze_time = time.time() - t0
        ok &= check("perf: 40-file project analyzed",
                    big_res["analyzed_files"] == 40,
                    f"{analyze_time:.2f}s")
        print(f"    (generated 40 files in {gen_time:.2f}s, "
              f"analyzed in {analyze_time:.2f}s)")

    finally:
        tmp.cleanup()

    print()
    print("RESULT:", "ALL PASS" if ok else "FAILURES PRESENT")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
