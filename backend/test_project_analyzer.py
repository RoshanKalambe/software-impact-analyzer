"""Tests for cross-file project analysis (project_analyzer)."""

import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

from app.analyzer.project_analyzer import analyze_project


PROJECT_FILES = {
    "database.py": '''
class Database:
    def connect(self):
        return "connected"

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
    "payment_service.py": '''
import database

class PaymentService:
    def __init__(self):
        self.db = database.Database()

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
    "utils.py": '''
def helper():
    return 42
''',
    "main.py": '''
from utils import helper
from order_service import OrderService
from database import Database as DB

def main():
    helper()
    db = DB()
    db.connect()

if __name__ == "__main__":
    main()
''',
    "circular_a.py": '''
import circular_b

def a():
    circular_b.b()
''',
    "circular_b.py": '''
import circular_a

def b():
    circular_a.a()
''',
    "pkg/__init__.py": "",
    "pkg/core.py": '''
class Core:
    def run(self):
        pass
''',
    "pkg/worker.py": '''
from .core import Core
from . import core as core_module

def work():
    c = Core()
    c.run()
    core_module.Core()
''',
}


def build_project():
    tmp = tempfile.TemporaryDirectory()
    root = Path(tmp.name)
    for rel, content in PROJECT_FILES.items():
        path = root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content)
    return tmp, root


def check(name, condition, detail=""):
    status = "PASS" if condition else "FAIL"
    print(f"[{status}] {name}" + (f" -- {detail}" if detail and not condition else ""))
    return condition


def main():
    tmp, root = build_project()
    try:
        result = analyze_project(root)
    finally:
        tmp.cleanup()

    ok = True

    # --- module dependencies ---
    ok &= check(
        "user_service depends on database module",
        "database" in result["module_dependencies"].get("user_service", []),
        str(result["module_dependencies"])
    )
    ok &= check(
        "order_service depends on user_service + payment_service",
        {"user_service", "payment_service"} <= set(
            result["module_dependencies"].get("order_service", [])
        ),
        str(result["module_dependencies"].get("order_service"))
    )
    ok &= check(
        "main depends on utils + order_service + database",
        {"utils", "order_service", "database"} <= set(
            result["module_dependencies"].get("main", [])
        ),
        str(result["module_dependencies"].get("main"))
    )
    ok &= check(
        "pkg.worker depends on pkg.core (relative import)",
        "pkg.core" in result["module_dependencies"].get("pkg.worker", []),
        str(result["module_dependencies"].get("pkg.worker"))
    )

    # --- circular dependencies ---
    cycles = result["circular_module_dependencies"]
    flat = {m for cycle in cycles for m in cycle}
    ok &= check(
        "circular dependency circular_a <-> circular_b detected",
        "circular_a" in flat and "circular_b" in flat,
        str(cycles)
    )

    # --- class dependencies (constructor/setter/field injection) ---
    class_deps = result["class_dependencies"]
    ok &= check(
        "UserService depends on Database (param injection)",
        "database.Database" in class_deps.get("user_service.UserService", []),
        str(class_deps.get("user_service.UserService"))
    )
    ok &= check(
        "PaymentService depends on Database (ctor + module.Class())",
        "database.Database" in class_deps.get("payment_service.PaymentService", []),
        str(class_deps.get("payment_service.PaymentService"))
    )
    ok &= check(
        "OrderService depends on UserService + PaymentService",
        {"user_service.UserService", "payment_service.PaymentService"}
        <= set(class_deps.get("order_service.OrderService", [])),
        str(class_deps.get("order_service.OrderService"))
    )

    # --- instance object types ---
    iot = result["instance_object_types"]
    ok &= check(
        "UserService.db typed as database.Database",
        iot.get("user_service.UserService", {}).get("db") == "database.Database",
        str(iot.get("user_service.UserService"))
    )
    ok &= check(
        "PaymentService.db typed as database.Database",
        iot.get("payment_service.PaymentService", {}).get("db") == "database.Database",
        str(iot.get("payment_service.PaymentService"))
    )
    ok &= check(
        "OrderService.users typed as user_service.UserService",
        iot.get("order_service.OrderService", {}).get("users")
        == "user_service.UserService",
        str(iot.get("order_service.OrderService"))
    )

    # --- method invocations across files ---
    inv = result["invocations"]
    ok &= check(
        "UserService.get_user -> database.Database.query",
        "database.Database.query"
        in inv.get("user_service.UserService.get_user", []),
        str(inv.get("user_service.UserService.get_user"))
    )
    ok &= check(
        "PaymentService.pay -> database.Database.connect",
        "database.Database.connect"
        in inv.get("payment_service.PaymentService.pay", []),
        str(inv.get("payment_service.PaymentService.pay"))
    )
    ok &= check(
        "OrderService.place_order -> UserService.get_user",
        "user_service.UserService.get_user"
        in inv.get("order_service.OrderService.place_order", []),
        str(inv.get("order_service.OrderService.place_order"))
    )
    ok &= check(
        "OrderService.place_order -> PaymentService.pay",
        "payment_service.PaymentService.pay"
        in inv.get("order_service.OrderService.place_order", []),
        str(inv.get("order_service.OrderService.place_order"))
    )
    ok &= check(
        "main.main -> database.Database.connect (local var of imported class)",
        "database.Database.connect" in inv.get("main.main", []),
        str(inv.get("main.main"))
    )
    ok &= check(
        "pkg.worker.work -> pkg.core.Core.run",
        "pkg.core.Core.run" in inv.get("pkg.worker.work", []),
        str(inv.get("pkg.worker.work"))
    )
    ok &= check(
        "circular_a.a -> circular_b.b (module.function call)",
        "circular_b.b" in result["function_dependencies"].get("circular_a.a", []),
        str(result["function_dependencies"].get("circular_a.a"))
    )

    # --- function dependencies ---
    fdeps = result["function_dependencies"]
    ok &= check(
        "main.main -> utils.helper",
        "utils.helper" in fdeps.get("main.main", []),
        str(fdeps.get("main.main"))
    )

    # --- function -> class usage (OrderService() etc.) ---
    fclass = result["function_class_dependencies"]
    ok &= check(
        "main.main uses database.Database (DB alias)",
        "database.Database" in fclass.get("main.main", []),
        str(fclass.get("main.main"))
    )

    # --- single-file backward compat: raw analyses still present ---
    ok &= check(
        "file_analyses contains per-file raw results",
        "database" in result["file_analyses"]
        and "Database" in result["file_analyses"]["database"]["classes"],
    )

    # --- graph sanity ---
    edge_types = {e["type"] for e in result["graph"]["edges"]}
    ok &= check(
        "graph contains imports/depends_on/calls edges",
        {"imports", "depends_on", "calls"} <= edge_types,
        str(edge_types)
    )

    print()
    print("RESULT:", "ALL PASS" if ok else "FAILURES PRESENT")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
