import ast
from os import name


class FunctionCallVisitor(ast.NodeVisitor):

    def __init__(self, root_function):
        self.root_function = root_function
        self.calls = []

    def visit_FunctionDef(self, node):

        if node is self.root_function:
            self.generic_visit(node)

    def visit_AsyncFunctionDef(self, node):

        if node is self.root_function:
            self.generic_visit(node)

    def visit_ClassDef(self, node):
        pass

    def visit_Call(self, node):

        if isinstance(node.func, ast.Name):
            self.calls.append(node.func.id)

        elif isinstance(node.func, ast.Attribute):
            self.calls.append(node.func.attr)

        self.generic_visit(node)


def analyze_python_code(source_code, tree=None):

    if tree is None:

        try:
            tree = ast.parse(source_code)

        except SyntaxError as error:
            return {
                "error": str(error)
            }

    analysis = {
        "classes": [],
        "functions": {},
        "methods": {},
        "imports": [],
        "function_calls": {},
        "function_lines": {},
        "method_lines": {},
        "class_inheritance": {},
        "class_attributes": {},
        "instance_attributes": {},
        "instance_object_types": {},
        "cross_class_method_calls": {},
        "attribute_usage": {},
        "class_dependencies": {},
        "function_dependencies": {}
    }

    # =====================================
    # COLLECT ALL CLASS NAMES
    # =====================================

    all_class_names = set()
    class_nodes = {}

    def collect_class_nodes(body, parent_name=None):

        for item in body:

            if isinstance(item, ast.ClassDef):

                if parent_name:
                    qualified_name = f"{parent_name}.{item.name}"
                else:
                    qualified_name = item.name

                all_class_names.add(item.name)

                class_nodes[id(item)] = qualified_name

                # Recursively detect nested classes
                collect_class_nodes(
                    item.body,
                    qualified_name
                )

    collect_class_nodes(tree.body)

    # =====================================
    # EXTRACT CLASSES, METHODS AND FUNCTIONS
    # =====================================

    # Store AST function nodes and their qualified names
    function_nodes = {}
    method_nodes = {}    

    def register_function(function_node, parent_name=None):

        if parent_name:
            qualified_name = f"{parent_name}.{function_node.name}"
        else:
            qualified_name = function_node.name

        arguments = [
            arg.arg for arg in function_node.args.args
        ]

        analysis["functions"][qualified_name] = arguments
        analysis["function_lines"][qualified_name] = function_node.lineno
        analysis["function_dependencies"][qualified_name] = []

        function_nodes[id(function_node)] = qualified_name

        # Detect nested functions
        for child in function_node.body:

            if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef)):
                register_function(child, qualified_name)

    nodes_to_process = list(tree.body)

    for class_node in ast.walk(tree):
        if (
            isinstance(class_node, ast.ClassDef)
            and class_node not in tree.body
        ):
            nodes_to_process.append(class_node)

    for node in nodes_to_process:

        # Extract classes and methods
        if isinstance(node, ast.ClassDef):
            class_name = class_nodes[id(node)]
            analysis["classes"].append(class_name)

            analysis["class_attributes"][class_name] = []
            analysis["instance_attributes"][class_name] = []
            analysis["instance_object_types"][class_name] = {}
            analysis["cross_class_method_calls"][class_name] = {}
            analysis["attribute_usage"][class_name] = {}
            analysis["class_dependencies"][class_name] = []

            # Extract class attributes
            for item in node.body:

                if isinstance(item, ast.Assign):

                    for target in item.targets:

                        if isinstance(target, ast.Name):

                            analysis["class_attributes"][class_name].append(
                                target.id
                            )

                elif isinstance(item, ast.AnnAssign):

                    if isinstance(item.target, ast.Name):

                        analysis["class_attributes"][class_name].append(
                            item.target.id
                        )

                        # Detect class attribute object types
                        object_type = None

                        if isinstance(item.annotation, ast.Name):
                            object_type = item.annotation.id

                        elif isinstance(item.annotation, ast.Attribute):
                            object_type = item.annotation.attr

                        # Resolve nested class annotation using enclosing scope
                        if object_type:
                            resolved_type = object_type

                            scope = class_name.rsplit(".", 1)[0] if "." in class_name else ""

                            while scope:
                                candidate = f"{scope}.{object_type}"

                                if candidate in class_nodes.values():
                                    resolved_type = candidate
                                    break

                                scope = (
                                    scope.rsplit(".", 1)[0]
                                    if "." in scope
                                    else ""
                                )

                            # Check whether the resolved type is a known class
                            if (
                                resolved_type in class_nodes.values()
                                or resolved_type in all_class_names
                            ):

                                analysis["instance_object_types"][class_name][
                                    item.target.id
                                ] = resolved_type

                                # Register field injection as class dependency
                                if (
                                    resolved_type != class_name
                                    and resolved_type not in analysis["class_dependencies"][class_name]
                                ):
                                    analysis["class_dependencies"][class_name].append(
                                        resolved_type
                                    )

            # Extract class inheritance
            base_classes = []

            known_class_names = set(class_nodes.values())

            for base in node.bases:

                if isinstance(base, ast.Name):
                    base_name = base.id

                elif isinstance(base, ast.Attribute):
                    base_name = base.attr

                else:
                    base_name = ast.dump(base)

                resolved_base = base_name

                # Resolve nested class inheritance
                scope = class_name.rsplit(".", 1)[0] if "." in class_name else ""

                while scope:

                    candidate = f"{scope}.{base_name}"

                    if candidate in known_class_names:
                        resolved_base = candidate
                        break

                    scope = scope.rsplit(".", 1)[0] if "." in scope else ""

                # Resolve top-level class inheritance
                if resolved_base == base_name and base_name in known_class_names:
                    resolved_base = base_name

                base_classes.append(resolved_base)

            analysis["class_inheritance"][class_name] = base_classes

            analysis["methods"][class_name] = {}

            # Extract methods and instance attributes
            for item in node.body:

                if isinstance(item, (ast.FunctionDef, ast.AsyncFunctionDef)):

                    arguments = [
                        arg.arg for arg in item.args.args
                    ]

                    analysis["methods"][class_name][item.name] = arguments

                    analysis["method_lines"].setdefault(class_name, {})
                    analysis["method_lines"][class_name][item.name] = item.lineno

                    method_key = f"{class_name}.{item.name}"
                    method_nodes[id(item)] = method_key

                    analysis["function_dependencies"][method_key] = []

                    # Detect nested functions inside class methods
                    for child in item.body:

                        if isinstance(
                            child,
                            (ast.FunctionDef, ast.AsyncFunctionDef)
                        ):

                            register_function(
                                child,
                                f"{class_name}.{item.name}"
                            )

                    # Initialize attribute usage
                    analysis["attribute_usage"][class_name][item.name] = []

                    # Detect method parameter types
                    parameter_types = {}

                    for arg in item.args.args:

                        if isinstance(arg.annotation, ast.Name):

                            annotation_name = arg.annotation.id
                            resolved_type = annotation_name

                            # Resolve nested class annotation using enclosing scope
                            scope = class_name.rsplit(".", 1)[0] if "." in class_name else ""

                            while scope:

                                candidate = f"{scope}.{annotation_name}"

                                if candidate in class_nodes.values():
                                    resolved_type = candidate
                                    break

                                scope = (
                                    scope.rsplit(".", 1)[0]
                                    if "." in scope
                                    else ""
                                )

                            # Check top-level class
                            if (
                                resolved_type == annotation_name
                                and annotation_name not in class_nodes.values()
                            ):
                                if annotation_name not in all_class_names:
                                    continue

                            parameter_types[arg.arg] = resolved_type

                    for child in ast.walk(item):

                        # Detect instance object types
                        if isinstance(child, ast.Assign):

                            for target in child.targets:

                                if (
                                    isinstance(target, ast.Attribute)
                                    and isinstance(target.value, ast.Name)
                                    and target.value.id == "self"
                                    and isinstance(child.value, ast.Call)
                                    and isinstance(child.value.func, ast.Name)
                                ):

                                    object_type = child.value.func.id

                                    if object_type in all_class_names:

                                        analysis["instance_object_types"][class_name][
                                            target.attr
                                        ] = object_type

                        # Detect constructor/setter-injected object types
                        if (
                            isinstance(child, ast.Assign)
                            and isinstance(child.value, ast.Name)
                            and child.value.id in parameter_types
                        ):

                            for target in child.targets:

                                if (
                                    isinstance(target, ast.Attribute)
                                    and isinstance(target.value, ast.Name)
                                    and target.value.id == "self"
                                ):

                                    analysis["instance_object_types"][class_name][
                                        target.attr
                                    ] = parameter_types[child.value.id]

                                    # Register constructor/setter injection as class dependency
                                    injected_type = parameter_types[child.value.id]

                                    if (
                                        injected_type != class_name
                                        and injected_type not in analysis["class_dependencies"][class_name]
                                    ):
                                        analysis["class_dependencies"][class_name].append(
                                            injected_type
                                        )

                        # Detect attribute usage
                        if isinstance(child, ast.Attribute):

                            if (
                                isinstance(child.value, ast.Name)
                                and child.value.id == "self"
                            ):

                                if (
                                    child.attr not in
                                    analysis["attribute_usage"][class_name][item.name]
                                ):

                                    analysis["attribute_usage"][class_name][item.name].append(
                                        child.attr
                                    )

                        # Detect instance attributes
                        if isinstance(child, ast.Assign):

                            for target in child.targets:

                                if (
                                    isinstance(target, ast.Attribute)
                                    and isinstance(target.value, ast.Name)
                                    and target.value.id == "self"
                                ):

                                    if (
                                        target.attr not in
                                        analysis["instance_attributes"][class_name]
                                    ):

                                        analysis["instance_attributes"][class_name].append(
                                            target.attr
                                        )

                        elif isinstance(child, ast.AnnAssign):

                            target = child.target

                            if (
                                isinstance(target, ast.Attribute)
                                and isinstance(target.value, ast.Name)
                                and target.value.id == "self"
                            ):

                                if (
                                    target.attr not in
                                    analysis["instance_attributes"][class_name]
                                ):

                                    analysis["instance_attributes"][class_name].append(
                                        target.attr
                                    )

                        # Detect class dependencies
                        if isinstance(child, ast.Call):

                            if isinstance(child.func, ast.Name):

                                dependency = child.func.id
                                resolved_dependency = dependency

                                # Resolve nested class using enclosing scope
                                scope = (
                                    class_name.rsplit(".", 1)[0]
                                    if "." in class_name
                                    else ""
                                )

                                while scope:

                                    candidate = f"{scope}.{dependency}"

                                    if candidate in class_nodes.values():
                                        resolved_dependency = candidate
                                        break

                                    scope = (
                                        scope.rsplit(".", 1)[0]
                                        if "." in scope
                                        else ""
                                    )

                                if (
                                    dependency in all_class_names
                                    and resolved_dependency != class_name
                                    and resolved_dependency not in
                                    analysis["class_dependencies"][class_name]
                                ):

                                    analysis["class_dependencies"][class_name].append(
                                        resolved_dependency
                                    )

        # Extract standalone and nested functions
        elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):

            register_function(node)

            arguments = [
                arg.arg for arg in node.args.args
            ]

            analysis["functions"][node.name] = arguments
            analysis["function_lines"][node.name] = node.lineno

            analysis["function_dependencies"][node.name] = []

        # Extract normal imports
        elif isinstance(node, ast.Import):

            for alias in node.names:
                analysis["imports"].append(alias.name)

        # Extract from imports
        elif isinstance(node, ast.ImportFrom):

            if node.module:
                analysis["imports"].append(node.module)

    # =====================================
    # RECURSIVE INHERITANCE RESOLUTION
    # =====================================

    def find_inherited_method(class_name, method_name, visited=None):

        if visited is None:
            visited = set()

        if class_name in visited:
            return None

        visited.add(class_name)

        for parent_class in analysis["class_inheritance"].get(class_name, []):

            # Check whether parent directly contains the method
            if method_name in analysis["methods"].get(parent_class, {}):

                return f"{parent_class}.{method_name}"

            # Search further up the inheritance hierarchy
            result = find_inherited_method(
                parent_class,
                method_name,
                visited
            )

            if result:
                return result

        return None
    
    # =====================================
    # RESOLVE CROSS-CLASS METHOD CALLS
    # =====================================

    # This block runs AFTER all classes are initialized.

    for class_node in nodes_to_process:

        if isinstance(class_node, ast.ClassDef):

            class_name = class_nodes[id(class_node)]

            for method in class_node.body:

                if isinstance(method, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    
                    local_object_types = {}

                    for child in ast.walk(method):

                        if isinstance(child, ast.Assign):

                            if isinstance(child.value, ast.Call):

                                # Handle self.Database()
                                if isinstance(child.value.func, ast.Attribute):

                                    if (
                                        isinstance(child.value.func.value, ast.Name)
                                        and child.value.func.value.id == "self"
                                    ):

                                        object_type = (
                                            f"{class_name}.{child.value.func.attr}"
                                        )

                                        if object_type in analysis["methods"]:

                                            for target in child.targets:

                                                if isinstance(target, ast.Name):
                                                    local_object_types[target.id] = object_type

                                # Handle Database()
                                elif isinstance(child.value.func, ast.Name):

                                    dependency = child.value.func.id
                                    resolved_type = None

                                    scope = (
                                        class_name.rsplit(".", 1)[0]
                                        if "." in class_name
                                        else ""
                                    )

                                    while scope:

                                        candidate = f"{scope}.{dependency}"

                                        if candidate in analysis["methods"]:
                                            resolved_type = candidate
                                            break

                                        scope = (
                                            scope.rsplit(".", 1)[0]
                                            if "." in scope
                                            else ""
                                        )

                                    if resolved_type is None and dependency in analysis["methods"]:
                                        resolved_type = dependency

                                    if resolved_type:

                                        for target in child.targets:

                                            if isinstance(target, ast.Name):
                                                local_object_types[target.id] = resolved_type

                    for child in ast.walk(method):

                        if isinstance(child, ast.Call):

                            if isinstance(child.func, ast.Attribute):

                                receiver = child.func.value
                                called_method = child.func.attr

                                # =====================================
                                # RESOLVE INHERITED METHOD CALLS
                                # =====================================

                                if (
                                    isinstance(receiver, ast.Name)
                                    and receiver.id == "self"
                                ):

                                    if called_method not in analysis["methods"].get(
                                        class_name, {}
                                    ):

                                        dependency = find_inherited_method(
                                            class_name,
                                            called_method
                                        )

                                        if dependency:

                                            analysis[
                                                "cross_class_method_calls"
                                            ][class_name].setdefault(
                                                method.name, []
                                            )

                                            if dependency not in analysis[
                                                "cross_class_method_calls"
                                            ][class_name][method.name]:

                                                analysis[
                                                    "cross_class_method_calls"
                                                ][class_name][method.name].append(
                                                    dependency
                                                )

                                # =====================================
                                # RESOLVE NORMAL CROSS-CLASS CALLS
                                # =====================================

                                elif (
                                    isinstance(receiver, ast.Attribute)
                                    and isinstance(receiver.value, ast.Name)
                                    and receiver.value.id == "self"
                                ):
                                    attribute_name = receiver.attr

                                    object_type = analysis[
                                        "instance_object_types"
                                    ][class_name].get(attribute_name)

                                    if (
                                        object_type
                                        and called_method in analysis[
                                            "methods"
                                        ].get(object_type, {})
                                    ):

                                        analysis[
                                            "cross_class_method_calls"
                                        ][class_name].setdefault(
                                            method.name, []
                                        )

                                        dependency = (
                                            f"{object_type}.{called_method}"
                                        )

                                        if dependency not in analysis[
                                            "cross_class_method_calls"
                                        ][class_name][method.name]:

                                            analysis[
                                                "cross_class_method_calls"
                                            ][class_name][method.name].append(
                                                dependency
                                            )
                                # =====================================
                                # RESOLVE LOCAL OBJECT METHOD CALLS
                                # =====================================

                                elif (
                                    isinstance(receiver, ast.Name)
                                    and receiver.id in local_object_types
                                ):

                                    object_type = local_object_types[receiver.id]

                                    if called_method in analysis["methods"].get(
                                        object_type, {}
                                    ):

                                        dependency = (
                                            f"{object_type}.{called_method}"
                                        )

                                        analysis[
                                            "cross_class_method_calls"
                                        ][class_name].setdefault(
                                            method.name, []
                                        )

                                        if dependency not in analysis[
                                            "cross_class_method_calls"
                                        ][class_name][method.name]:

                                            analysis[
                                                "cross_class_method_calls"
                                            ][class_name][method.name].append(
                                                dependency
                                            )

    # =====================================
    # EXTRACT FUNCTION CALLS AND DEPENDENCIES
    # =====================================

    for node in ast.walk(tree):

        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):

            visitor = FunctionCallVisitor(node)
            visitor.visit(node)

            calls = visitor.calls

            # Handle standalone and nested functions
            if id(node) in function_nodes:

                qualified_name = function_nodes[id(node)]

                analysis["function_calls"][qualified_name] = calls

                for call in calls:

                    dependency = None

                    # Check nested function inside the current function
                    candidate = f"{qualified_name}.{call}"

                    if candidate in analysis["functions"]:
                        dependency = candidate

                    # Check parent scopes
                    if dependency is None:

                        parent_scope = qualified_name

                        while "." in parent_scope:

                            parent_scope = parent_scope.rsplit(".", 1)[0]

                            candidate = f"{parent_scope}.{call}"

                            if candidate in analysis["functions"]:
                                dependency = candidate
                                break

                    # Check normal standalone function
                    if (
                        dependency is None
                        and call in analysis["functions"]
                    ):
                        dependency = call

                    if (
                        dependency
                        and dependency != qualified_name
                        and dependency not in analysis["function_dependencies"][qualified_name]
                    ):

                        analysis["function_dependencies"][qualified_name].append(
                            dependency
                        )

            # Handle class methods
            elif id(node) in method_nodes:

                method_key = method_nodes[id(node)]

                analysis["function_calls"][method_key] = calls

                # Detect nested function dependencies
                for call in calls:

                    dependency = f"{method_key}.{call}"

                    if dependency in analysis["functions"]:

                        if dependency not in analysis["function_dependencies"][method_key]:

                            analysis["function_dependencies"][method_key].append(
                                dependency
                            )

    return analysis


# =====================================
# TESTING
# =====================================

if __name__ == "__main__":

    test_code = """
class OuterService:

    class Database:
        def connect(self):
            print("Connected")

    class UserService:
        db: Database

        def get_user(self):
            self.db.connect()
"""

    result = analyze_python_code(test_code)
    print(result)
        