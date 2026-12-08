# AI-Powered Software Change Impact Analysis and Prediction System

Analyzes changes in a software project's source code and identifies which
components, classes, methods, functions and dependencies may be affected —
with an explainable risk assessment — before deployment.

## Architecture

```
frontend/   React + Vite UI (pages: Dashboard, Projects, Upload,
            Compare, Impact Analysis, Dependency Graph)
backend/    FastAPI + SQLAlchemy + MySQL/MariaDB
    app/analyzer/    AST analysis engine (pure Python, no DB)
        ast_analyzer.py      single-file analyzer (classes, methods,
                             imports, inheritance, injections)
        project_analyzer.py  cross-file dependency resolution
        ast_diff.py          entity-level diff (ast.dump hashing)
        impact_analyzer.py   reverse-graph impact propagation
        risk_predictor.py    rule-based risk scoring (0-100)
    app/services/     upload, file comparison, analysis orchestration
    app/routes/       REST API
```

## How it works

1. **Upload** a project ZIP → stored under `backend/uploads/`, recorded in DB.
2. **Upload versions** of the same project.
3. **Compare** two versions: SHA-256 file diff + AST entity diff
   (added/deleted/modified functions, methods, class structures).
4. **Analyze** a version: cross-file dependency graph
   (imports, calls, inheritance, constructor/setter/field injection).
5. **Impact analysis**: changed entities propagate through the reverse
   dependency graph → directly and indirectly affected components with
   reasons. Deleted entities are resolved against the old version's graph.
6. **Risk prediction**: explainable 0-100 score
   (Low / Medium / High / Critical) from blast radius, dependency depth,
   change volume, deletions, class changes and centrality.

## Setup

### Backend

```bash
cd backend
python -m venv .venv
.venv/Scripts/activate          # Windows
# source .venv/bin/activate     # Linux/macOS
pip install -r requirements.txt
copy .env.example .env          # fill in DB credentials
# create the MySQL database 'software_impact_analyzer' (XAMPP works)
uvicorn app.main:app --reload   # http://localhost:8000/docs
```

### Frontend

```bash
cd frontend
npm install
npm run dev                     # http://localhost:5173
```

## API endpoints

| Method | Endpoint | Description |
|---|---|---|
| GET | `/projects` | List all projects |
| POST | `/projects/upload` | Upload project ZIP (becomes v1) |
| GET | `/projects/{id}/versions` | Version history |
| POST | `/projects/{id}/versions` | Upload new version (multipart `file`) |
| GET | `/projects/{id}/compare?version1_id&version2_id` | SHA-256 file comparison |
| GET | `/projects/{id}/compare/ast?...&include_unchanged=` | AST entity-level diff |
| POST | `/projects/{id}/versions/{vid}/analyze` | Cross-file project analysis |
| GET | `/projects/{id}/versions/{vid}/files/{path}/analysis` | Single-file analysis |
| GET | `/projects/{id}/versions/{vid}/graph` | Dependency graph (nodes/edges) |
| GET | `/projects/{id}/impact?version1_id&version2_id` | Impact report + risk prediction |

## Tests

```bash
cd backend
python test_project_analyzer.py   # cross-file dependency resolution
python test_ast_diff.py           # AST-level change detection
python test_impact_analyzer.py    # impact propagation + risk scoring
python test_edge_cases.py         # robustness + performance smoke test
python test_comparison.py         # file comparison service
```

## Limitations

- Python source analysis only (AST-based); other languages not yet supported.
- Static analysis only — dynamic dispatch, `getattr`, `importlib` and
  runtime type changes are not resolved.
- Star imports (`from x import *`) are reported as unresolved.
- Entity identity is by qualified name; renames appear as delete+add.
- Analysis is computed on demand (no caching layer yet).
