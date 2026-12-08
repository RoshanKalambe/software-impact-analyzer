"""Tests for the impact analysis engine (impact_analyzer.compute_impact)."""

import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

from app.analyzer.impact_analyzer import compute_impact
from app.analyzer.project_analyzer import analyze_project
from app.analyzer.risk_predictor import predict_impact
from app.services.analysis_service import compare_versions_ast


COMMON = {
    "payment_service.py": '''
from database import Database

class PaymentService:
    def __init__(self, db: Database):
        self.db = db

    def pay(self):
        self.db.connect()
''',
    "order_service.py": '''
from user_service import UserService
from payment_service import PaymentService

class OrderService:
    def __init__(self, users: UserService, payments: PaymentService):
        self.users = users
        self.payments = payments

    def place_order(self):
        self.users.get_user()
        self.payments.pay()
''',
    "admin_service.py": '''
from user_service import UserService

class AdminService(UserService):
    def promote(self):
        self.get_user()
''',
    "main.py": '''
from utils import helper
from order_service import OrderService

def main():
    helper()
    svc = OrderService(None, None)
    svc.place_order()
''',
    "report_service.py": '''
from main import main

def run_report():
    main()
''',
}

V1 = {
    **COMMON,
    "database.py": '''
class Database:
    def connect(self):
        return "connected-v1"

    def query(self, sql):
        return []
''',
    "user_service.py": '''
from database import Database

class UserService:
    def __init__(self, db: Database):
        self.db = db

    def get_user(self):
        return self.db.query("users")
''',
    "utils.py": '''
def helper():
    return 1
''',
}

V2 = {
    **COMMON,
    "database.py": '''
class Database:
    def connect(self):
        return "connected-v2"

    def query(self, sql):
        return []
''',
    "user_service.py": '''
from database import Database

class UserService:
    def __init__(self, db: Database):
        self.db = db

    def get_user(self):
        return self.db.query("users-v2")
''',
    "utils.py": '''
def other():
    return 2
''',
}


def check(name, condition, detail=""):
    status = "PASS" if condition else "FAIL"
    print(f"[{status}] {name}" + (f" -- {detail}" if detail and not condition else ""))
    return condition


def main():
    tmp = tempfile.TemporaryDirectory()
    try:
        root = Path(tmp.name)
        v1, v2 = root / "v1", root / "v2"
        v1.mkdir()
        v2.mkdir()
        for rel, content in V1.items():
            (v1 / rel).write_text(content)
        for rel, content in V2.items():
            (v2 / rel).write_text(content)

        ast_diff = compare_versions_ast(v1, v2)
        a1 = analyze_project(v1)
        a2 = analyze_project(v2)
        result = compute_impact(ast_diff, a1, a2)
        prediction = predict_impact(result, a2, ast_diff)
    finally:
        tmp.cleanup()

    ok = True
    impact = result
    affected = {a["entity"]: a for a in impact["affected"]}
    changes = {(c["entity"], c["change"]) for c in impact["changes"]}

    # ---------- changes ----------
    ok &= check(
        "Database.connect modified detected",
        ("database.Database.connect", "modified") in changes,
        str(impact["changes"])
    )
    ok &= check(
        "UserService.get_user modified detected",
        ("user_service.UserService.get_user", "modified") in changes,
    )
    ok &= check(
        "utils.helper deleted detected",
        ("utils.helper", "deleted") in changes,
    )

    # ---------- direct impact (level 1) ----------
    ok &= check(
        "PaymentService.pay directly affected (calls Database.connect)",
        affected.get("payment_service.PaymentService.pay", {}).get("level") == 1
        and affected["payment_service.PaymentService.pay"]["impact"] == "direct",
        str(affected.get("payment_service.PaymentService.pay"))
    )
    ok &= check(
        "pay reason mentions Database.connect",
        any("database.Database.connect" in r
            for r in affected["payment_service.PaymentService.pay"]["reasons"]),
        str(affected["payment_service.PaymentService.pay"]["reasons"])
    )
    ok &= check(
        "OrderService.place_order directly affected (calls get_user)",
        affected.get("order_service.OrderService.place_order", {}).get("level") == 1,
        str(affected.get("order_service.OrderService.place_order"))
    )
    ok &= check(
        "AdminService.promote directly affected (inherited get_user call)",
        affected.get("admin_service.AdminService.promote", {}).get("level") == 1,
        str(affected.get("admin_service.AdminService.promote"))
    )
    ok &= check(
        "main.main directly affected (calls deleted utils.helper)",
        affected.get("main.main", {}).get("level") == 1
        and any("deleted" in r for r in affected["main.main"]["reasons"]),
        str(affected.get("main.main"))
    )

    # ---------- indirect impact (level 2) ----------
    ok &= check(
        "report_service.run_report indirectly affected (calls main.main)",
        affected.get("report_service.run_report", {}).get("level") == 2
        and affected["report_service.run_report"]["impact"] == "indirect",
        str(affected.get("report_service.run_report"))
    )

    # ---------- changed entities are NOT in affected ----------
    ok &= check(
        "changed entities excluded from affected list",
        "database.Database.connect" not in affected
        and "user_service.UserService.get_user" not in affected,
    )

    # ---------- class-level propagation ----------
    # A modified method also marks its class structure as changed, so
    # class-level dependents (injection, inheritance) are affected too.
    ok &= check(
        "PaymentService class affected (depends on changed Database)",
        affected.get("payment_service.PaymentService", {}).get("level") == 1
        and any("depends on" in r
                for r in affected["payment_service.PaymentService"]["reasons"]),
        str(affected.get("payment_service.PaymentService"))
    )
    ok &= check(
        "AdminService class affected (inherits changed UserService)",
        affected.get("admin_service.AdminService", {}).get("level") == 1
        and any("inherits" in r
                for r in affected["admin_service.AdminService"]["reasons"]),
        str(affected.get("admin_service.AdminService"))
    )
    ok &= check(
        "OrderService class affected (depends on changed UserService)",
        affected.get("order_service.OrderService", {}).get("level") == 1,
        str(affected.get("order_service.OrderService"))
    )

    # ---------- summary ----------
    s = impact["summary"]
    ok &= check(
        "summary counts consistent",
        s["changed_entities"] == 6
        and s["directly_affected"] == 7
        and s["indirectly_affected"] == 1,
        str(s)
    )

    # ---------- risk prediction ----------
    ok &= check(
        "risk level is High for this change set",
        prediction["risk_level"] == "High",
        str(prediction["risk_level"])
    )
    ok &= check(
        "risk score in expected range",
        46 <= prediction["risk_score"] <= 75,
        str(prediction["risk_score"])
    )
    ok &= check(
        "all factors have explanations",
        all(f["explanation"] for f in prediction["factors"])
        and len(prediction["factors"]) == 7,
        str(prediction["factors"])
    )
    ok &= check(
        "recommendations mention deleted entities",
        any("deleted" in r for r in prediction["recommendations"]),
        str(prediction["recommendations"])
    )

    # ---------- no-change case -> Low ----------
    tmp2 = tempfile.TemporaryDirectory()
    try:
        r2 = Path(tmp2.name)
        same = r2 / "same"
        same.mkdir()
        for rel, content in V1.items():
            (same / rel).write_text(content)
        d2 = compare_versions_ast(same, same)
        b1 = analyze_project(same)
        b2 = analyze_project(same)
        imp2 = compute_impact(d2, b1, b2)
        pred2 = predict_impact(imp2, b2, d2)
    finally:
        tmp2.cleanup()

    ok &= check(
        "identical versions -> Low risk, score 0",
        pred2["risk_level"] == "Low" and pred2["risk_score"] == 0,
        f"{pred2['risk_level']} {pred2['risk_score']}"
    )

    print()
    print("RESULT:", "ALL PASS" if ok else "FAILURES PRESENT")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
