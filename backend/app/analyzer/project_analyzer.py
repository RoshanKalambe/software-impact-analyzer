"""
Whole-project (cross-file) analysis built on top of the single-file
AST analyzer.

``analyze_project(project_path)`` discovers every Python file under
``project_path``, runs the existing per-file analyzer on each of them
and then resolves imports, symbol references and method calls across
file boundaries.

Project-wide names are module-qualified, e.g.::

    sample_project.database.Database.connect

The single-file analyzer (:func:`analyze_python_code`) is not modified
behaviourally; this module only consumes its output and adds a second
resolution pass over the same ASTs.
"""

import ast
from collections import defaultdict
from pathlib import Path

try:
    from app.analyzer.ast_analyzer import analyze_python_code
except ImportError:  # pragma: no cover - allows running as a script
    from ast_analyzer import analyze_python_code


# =====================================================================
# SMALL PURE HELPERS
# =====================================================================

def _module_name(file_path, root):
    """Dotted module name for a file relative to the project root."""

    rel = file_path.relative_to(root).with_suffix("")
    parts = list(rel.parts)

    if parts and parts[-1] == "__init__":
        parts = parts[:-1]

    if not parts:
        return file_path.stem

    return ".".join(parts)


def _dotted_name(node):
    """Return the dotted name for Name/Attribute chains, else None."""

    if isinstance(node, ast.Name):
        return node.id

    if isinstance(node, ast.Attribute):
        base = _dotted_name(node.value)
        if base:
            return f"{base}.{node.attr}"

    return None


def _collect_imports(tree):
    """Collect import records from a module AST.

    Returns a list of dicts::

        {"kind": "import", "module": "a.b", "asname": "x" | None}
        {"kind": "from",   "module": "a.b" | "",
         "names": [(name, asname), ...], "level": int}
    """

    imports = []

    for node in ast.walk(tree):

        if isinstance(node, ast.Import):

            for alias in node.names:
                imports.append({
                    "kind": "import",
                    "module": alias.name,
                    "asname": alias.asname
                })

        elif isinstance(node, ast.ImportFrom):

            imports.append({
                "kind": "from",
                "module": node.module or "",
                "names": [(a.name, a.asname) for a in node.names],
                "level": node.level or 0
            })

    return imports


def _collect_defs(body, prefix="", parent_is_class=False):
    """Collect ClassDef/FunctionDef nodes with qualified names.

    Returns {"classes": [(node, "Outer.Inner")],
             "functions": [(node, "Outer.Inner.method", is_method)]}
    """

    classes = []
    functions = []

    def rec(items, prefix, in_class):

        for node in items:

            if isinstance(node, ast.ClassDef):

                qname = f"{prefix}{node.name}"
                classes.append((node, qname))
                rec(node.body, f"{qname}.", True)

            elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):

                qname = f"{prefix}{node.name}"
                functions.append((node, qname, in_class))
                rec(node.body, f"{qname}.", False)

    rec(body, prefix, parent_is_class)
    return {"classes": classes, "functions": functions}


def _own_nodes(function_node):
    """Yield nodes inside a function without descending into nested
    function/class definitions (those are analyzed separately)."""

    stack = list(function_node.body)

    while stack:

        node = stack.pop()
        yield node

        if isinstance(
            node,
            (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)
        ):
            continue

        stack.extend(ast.iter_child_nodes(node))


def _find_cycles(graph):
    """Detect cycles in a {node: [nodes]} directed graph."""

    cycles = []
    state = {}
    stack = []

    def dfs(node):

        state[node] = 1
        stack.append(node)

        for nxt in graph.get(node, []):

            if state.get(nxt, 0) == 0:
                dfs(nxt)

            elif state.get(nxt) == 1:
                start = stack.index(nxt)
                cycles.append(stack[start:] + [nxt])

        stack.pop()
        state[node] = 2

    for node in graph:
        if state.get(node, 0) == 0:
            dfs(node)

    # De-duplicate rotations of the same cycle
    unique = []
    seen = set()

    for cycle in cycles:
        key = tuple(sorted(cycle[:-1]))
        if key not in seen:
            seen.add(key)
            unique.append(cycle)

    return unique


# =====================================================================
# PROJECT ANALYZER
# =====================================================================

class ProjectAnalyzer:

    def __init__(self, project_path):

        self.root = Path(project_path)

        # module name -> file info
        self.files = {}
        # module name -> relative path
        self.modules = {}
        self.warnings = []

        # module name -> {"classes": {name: fqcn}, "functions": {name: fqname}}
        self.module_symbols = {}
        # module name -> {"symbols": {}, "modules": {}, "path_aliases": {}, "unresolved": []}
        self.bindings = {}
        self.module_dependencies = defaultdict(list)

        # module name -> {global_name: class fqcn}
        self.module_globals = defaultdict(dict)

        # ---- merged project-wide indexes ----
        self.classes = {}                    # fqcn -> info
        self.functions = {}                  # fqname -> info
        self.methods_index = defaultdict(set)  # fqcn -> {method names}
        self.class_inheritance = {}          # fqcn -> [fqcn bases]
        self.class_dependencies = defaultdict(list)
        self.instance_object_types = defaultdict(dict)  # fqcn -> {attr: fqtype}
        self.function_dependencies = defaultdict(list)
        self.function_class_dependencies = defaultdict(list)
        self.invocations = defaultdict(list)  # caller fq -> [method fq]

    # -----------------------------------------------------------------
    # DISCOVERY / PER-FILE ANALYSIS
    # -----------------------------------------------------------------

    def _discover_files(self):

        if not self.root.is_dir():
            raise ValueError(f"Project directory does not exist: {self.root}")

        for path in sorted(self.root.rglob("*.py")):

            if "__pycache__" in path.parts:
                continue

            module = _module_name(path, self.root)

            if module in self.modules:
                self.warnings.append(
                    f"Duplicate module name '{module}' for {path}; "
                    "the first file wins."
                )
                continue

            rel = path.relative_to(self.root).as_posix()
            self.modules[module] = rel
            self.files[module] = {
                "path": rel,
                "file_path": path,
                "is_init": path.name == "__init__.py"
            }

    def _analyze_files(self):

        for module, info in self.files.items():

            try:
                source = info["file_path"].read_text(
                    encoding="utf-8", errors="replace"
                )
            except OSError as error:
                info["error"] = f"Could not read file: {error}"
                continue

            try:
                tree = ast.parse(source)
            except SyntaxError as error:
                info["error"] = str(error)
                continue

            info["tree"] = tree
            info["analysis"] = analyze_python_code(source, tree=tree)
            info["imports"] = _collect_imports(tree)

    # -----------------------------------------------------------------
    # MODULE SYMBOL TABLES
    # -----------------------------------------------------------------

    def _build_module_symbols(self):

        for module, info in self.files.items():

            raw = info.get("analysis")
            if not raw or "error" in raw:
                continue

            symbols = {"classes": {}, "functions": {}}

            # Only top-level names are importable
            for class_name in raw.get("classes", []):
                if "." not in class_name:
                    symbols["classes"][class_name] = f"{module}.{class_name}"

            for func_name in raw.get("functions", {}):
                if "." not in func_name:
                    symbols["functions"][func_name] = f"{module}.{func_name}"

            self.module_symbols[module] = symbols

    def _seed_merged_indexes(self):
        """Merge per-file analysis results into project-wide indexes.

        Loop 1 builds class/function indexes; loop 2 seeds dependency
        maps (which need the complete class index to resolve types).
        """

        # ---- Loop 1: entities ----
        for module, info in self.files.items():

            raw = info.get("analysis")
            if not raw or "error" in raw:
                continue

            for class_name in raw.get("classes", []):

                fqcn = f"{module}.{class_name}"

                method_lines = raw.get("method_lines", {}).get(class_name, {})
                methods = {}

                for method_name, args in raw.get("methods", {}).get(
                    class_name, {}
                ).items():
                    methods[method_name] = {
                        "arguments": args,
                        "line": method_lines.get(method_name)
                    }

                self.classes[fqcn] = {
                    "module": module,
                    "name": class_name,
                    "methods": methods,
                    "attributes": raw.get("class_attributes", {}).get(
                        class_name, []
                    ),
                    "instance_attributes": raw.get(
                        "instance_attributes", {}
                    ).get(class_name, []),
                    "attribute_usage": raw.get("attribute_usage", {}).get(
                        class_name, {}
                    )
                }
                self.methods_index[fqcn] = set(methods)

            for func_name, args in raw.get("functions", {}).items():

                fqname = f"{module}.{func_name}"

                self.functions[fqname] = {
                    "module": module,
                    "name": func_name,
                    "arguments": args,
                    "line": raw.get("function_lines", {}).get(func_name)
                }

        # ---- Loop 2: dependencies ----
        for module, info in self.files.items():

            raw = info.get("analysis")
            if not raw or "error" in raw:
                continue

            for caller, deps in raw.get("function_dependencies", {}).items():
                caller_fq = f"{module}.{caller}"
                for dep in deps:
                    self._dep(self.function_dependencies, caller_fq,
                              f"{module}.{dep}")

            for class_name, deps in raw.get("class_dependencies", {}).items():
                class_fq = f"{module}.{class_name}"
                for dep in deps:
                    dep_fq = f"{module}.{dep}"
                    if dep_fq in self.classes or dep == class_name:
                        self._dep(self.class_dependencies, class_fq, dep_fq)

            for class_name, method_map in raw.get(
                "cross_class_method_calls", {}
            ).items():
                for method_name, deps in method_map.items():
                    caller = f"{module}.{class_name}.{method_name}"
                    for dep in deps:
                        callee = f"{module}.{dep}"
                        dep_class = dep.rsplit(".", 1)[0]
                        if f"{module}.{dep_class}" in self.classes:
                            self._dep(self.invocations, caller, callee)

            for class_name, types in raw.get(
                "instance_object_types", {}
            ).items():
                class_fq = f"{module}.{class_name}"
                for attr, type_name in types.items():
                    type_fq = f"{module}.{type_name}"
                    self.instance_object_types[class_fq][attr] = (
                        type_fq if type_fq in self.classes else type_name
                    )

    @staticmethod
    def _dep(mapping, key, value):
        if value != key and value not in mapping[key]:
            mapping[key].append(value)

    # -----------------------------------------------------------------
    # IMPORT BINDINGS
    # -----------------------------------------------------------------

    def _resolve_module_name(self, dotted, importer):
        """Resolve a written module path to a canonical module name.

        Resolution order:
          1. exact match against discovered modules
          2. suffix match (``import database`` -> ``pkg.database``)
        """

        if not dotted:
            return None

        if dotted in self.modules:
            return dotted

        candidates = [
            m for m in self.modules
            if m.endswith("." + dotted)
        ]

        if not candidates:
            return None

        if len(candidates) > 1:
            # Prefer the candidate sharing the longest prefix with
            # the importing module (same package wins).
            imp_parts = importer.split(".") if importer else []

            def score(module):
                parts = module.split(".")
                common = 0
                for a, b in zip(parts, imp_parts):
                    if a != b:
                        break
                    common += 1
                return (common, len(parts))

            candidates.sort(key=score, reverse=True)
            self.warnings.append(
                f"Ambiguous import '{dotted}' in '{importer}'; "
                f"resolved to '{candidates[0]}'."
            )

        return candidates[0]

    def _build_bindings(self):

        for module, info in self.files.items():

            binding = {
                "symbols": {},       # local name -> ("class"|"function", fq)
                "modules": {},       # local name -> canonical module
                "path_aliases": {},  # written dotted path -> canonical module
                "unresolved": []
            }
            self.bindings[module] = binding

        for module, info in self.files.items():

            binding = self.bindings[module]

            for imp in info.get("imports", []):

                if imp["kind"] == "import":

                    target = self._resolve_module_name(imp["module"], module)

                    if target is None:
                        binding["unresolved"].append(imp["module"])
                        continue

                    binding["path_aliases"][imp["module"]] = target
                    bound = imp["asname"] or imp["module"].split(".")[0]
                    binding["modules"][bound] = target
                    self._dep(self.module_dependencies, module, target)

                else:  # from-import

                    self._bind_from_import(module, binding, imp)

    def _bind_from_import(self, module, binding, imp):

        written = imp["module"]
        level = imp["level"]

        # ---- resolve the module part ----
        if level:
            parts = module.split(".") if module else []
            # For __init__.py the module *is* the package, so level 1
            # refers to the package itself rather than its parent.
            is_init = self.files.get(module, {}).get("is_init", False)
            keep = max(len(parts) - level + (1 if is_init else 0), 0)
            base_parts = parts[:keep]
            if written:
                base_parts = base_parts + written.split(".")
            dotted = ".".join(base_parts)
        else:
            dotted = written

        resolved = self._resolve_module_name(dotted, module) if dotted else None
        base_for_names = resolved or dotted

        if resolved:
            self._dep(self.module_dependencies, module, resolved)

        for name, asname in imp["names"]:

            if name == "*":
                binding["unresolved"].append(
                    f"{written}.* (star import)"
                )
                continue

            local = asname or name
            placed = False

            # 1) symbol inside the resolved module
            if resolved and resolved in self.module_symbols:
                symbols = self.module_symbols[resolved]
                if name in symbols["classes"]:
                    binding["symbols"][local] = (
                        "class", symbols["classes"][name]
                    )
                    placed = True
                elif name in symbols["functions"]:
                    binding["symbols"][local] = (
                        "function", symbols["functions"][name]
                    )
                    placed = True

            # 2) submodule: base.name
            if not placed and base_for_names:
                sub = self._resolve_module_name(
                    f"{base_for_names}.{name}", module
                )
                if sub:
                    binding["modules"][local] = sub
                    binding["path_aliases"][f"{base_for_names}.{name}"] = sub
                    self._dep(self.module_dependencies, module, sub)
                    placed = True

            # 3) absolute module written without dots resolved earlier
            if not placed and level == 0 and written:
                sub = self._resolve_module_name(name, module)
                if sub:
                    binding["modules"][local] = sub
                    self._dep(self.module_dependencies, module, sub)
                    placed = True

            if not placed:
                binding["unresolved"].append(
                    f"{written}.{name}" if written else name
                )

    # -----------------------------------------------------------------
    # NAME / TYPE RESOLUTION HELPERS
    # -----------------------------------------------------------------

    def _resolve_name(self, name, module, binding):
        """Resolve a plain identifier.

        Returns ("class"|"function"|"module", target) or None.
        """

        # Names defined in this file shadow imports
        symbols = self.module_symbols.get(module)
        if symbols:
            if name in symbols["classes"]:
                return ("class", symbols["classes"][name])
            if name in symbols["functions"]:
                return ("function", symbols["functions"][name])

        if name in binding["symbols"]:
            return binding["symbols"][name]

        if name in binding["modules"]:
            return ("module", binding["modules"][name])

        return None

    def _module_symbol(self, module, rest):
        """Resolve symbol path ``rest`` inside canonical ``module``."""

        if not rest:
            return ("module", module)

        symbol = ".".join(rest)
        fq = f"{module}.{symbol}"

        if fq in self.classes:
            return ("class", fq)
        if fq in self.functions:
            return ("function", fq)

        symbols = self.module_symbols.get(module)
        if symbols and symbol in symbols["classes"]:
            return ("class", symbols["classes"][symbol])
        if symbols and symbol in symbols["functions"]:
            return ("function", symbols["functions"][symbol])

        return None

    def _resolve_dotted(self, dotted, module, binding):
        """Resolve a dotted path such as ``database.Database`` or
        ``pkg.mod.func`` to ("class"|"function"|"module", target)."""

        if not dotted:
            return None

        parts = dotted.split(".")

        # 1) longest prefix that is a canonical module
        for i in range(len(parts), 0, -1):
            prefix = ".".join(parts[:i])
            if prefix in self.modules:
                return self._module_symbol(prefix, parts[i:])

        # 2) longest prefix matching a written import alias
        for i in range(len(parts), 0, -1):
            prefix = ".".join(parts[:i])
            if prefix in binding["path_aliases"]:
                canonical = binding["path_aliases"][prefix]
                return self._module_symbol(canonical, parts[i:])

        # 3) first component bound by ``import x [as y]``
        if parts[0] in binding["modules"]:
            canonical = binding["modules"][parts[0]]
            return self._module_symbol(canonical, parts[1:])

        # 4) file-relative class (e.g. Outer.Inner or database.Database
        #    when database.py sits next to this file)
        candidate = f"{module}.{dotted}"
        if candidate in self.classes:
            return ("class", candidate)

        return None

    def _resolve_type_node(self, node, module, binding):
        """Resolve an annotation node to ("class", fqcn) or None."""

        if node is None:
            return None

        target = node

        # Unwrap subscripts like Optional[X] / list[X]
        while isinstance(target, ast.Subscript):
            target = target.slice

        dotted = _dotted_name(target)
        if not dotted:
            return None

        if "." in dotted:
            resolved = self._resolve_dotted(dotted, module, binding)
        else:
            resolved = self._resolve_name(dotted, module, binding)

        if resolved and resolved[0] == "class":
            return resolved

        return None

    def _resolve_base(self, node, module, binding):
        """Resolve a base-class expression to an fqcn (best effort)."""

        dotted = _dotted_name(node)

        if dotted:
            resolved = (
                self._resolve_dotted(dotted, module, binding)
                if "." in dotted
                else self._resolve_name(dotted, module, binding)
            )
            if resolved and resolved[0] == "class":
                return resolved[1]
            return dotted

        return ast.dump(node)

    def _find_method_owner(self, class_name, method_name):
        """Find the class in the (cross-file) hierarchy that defines
        ``method_name``, searching base classes recursively."""

        if method_name in self.methods_index.get(class_name, set()):
            return class_name

        visited = set()

        def rec(current):
            if current in visited or current not in self.classes:
                return None
            visited.add(current)
            for base in self.class_inheritance.get(current, []):
                if method_name in self.methods_index.get(base, set()):
                    return base
                found = rec(base)
                if found:
                    return found
            return None

        return rec(class_name)

    # -----------------------------------------------------------------
    # CROSS-FILE RESOLUTION PASS
    # -----------------------------------------------------------------

    def _infer_value_type(self, node, module, binding,
                          local_types, param_types, owner):
        """Infer the class type produced by an expression, if any."""

        if isinstance(node, ast.Call):
            return self._constructor_type(node.func, module, binding,
                                          owner)

        if isinstance(node, ast.Name):
            return (
                local_types.get(node.id)
                or param_types.get(node.id)
                or self.module_globals.get(module, {}).get(node.id)
            )

        if isinstance(node, ast.Attribute):

            # self.x -> declared instance type
            if (
                isinstance(node.value, ast.Name)
                and node.value.id == "self"
                and owner
            ):
                return self.instance_object_types.get(owner, {}).get(
                    node.attr
                )

            # obj.field -> instance type of obj's class
            dotted = _dotted_name(node)
            if dotted and "." in dotted:
                head, _, rest = dotted.partition(".")
                resolved = self._resolve_name(head, module, binding)
                if resolved and resolved[0] == "class":
                    return self.instance_object_types.get(
                        resolved[1], {}
                    ).get(rest.split(".")[0])

        return None

    def _constructor_type(self, func, module, binding, owner):
        """Resolve ``func`` of a Call to a class fqcn, if it is a
        constructor call."""

        if isinstance(func, ast.Name):
            resolved = self._resolve_name(func.id, module, binding)
            if resolved and resolved[0] == "class":
                return resolved[1]
            return None

        if isinstance(func, ast.Attribute):

            # self.NestedClass()
            if (
                isinstance(func.value, ast.Name)
                and func.value.id == "self"
                and owner
            ):
                candidate = f"{owner}.{func.attr}"
                if candidate in self.classes:
                    return candidate

            dotted = _dotted_name(func)
            if dotted:
                resolved = (
                    self._resolve_dotted(dotted, module, binding)
                    if "." in dotted
                    else self._resolve_name(dotted, module, binding)
                )
                if resolved and resolved[0] == "class":
                    return resolved[1]

        return None

    def _bind_target(self, target, type_name, local_types, owner):
        """Record the type of an assignment target."""

        if isinstance(target, ast.Name):
            local_types[target.id] = type_name

        elif (
            isinstance(target, ast.Attribute)
            and isinstance(target.value, ast.Name)
            and target.value.id == "self"
            and owner
        ):
            self.instance_object_types[owner][target.attr] = type_name
            self._dep(self.class_dependencies, owner, type_name)

    def _resolve_receiver(self, node, module, binding,
                          local_types, param_types, owner):
        """Resolve the receiver of ``x.y()`` to ("class"|"module", target)."""

        if isinstance(node, ast.Name):

            name = node.id

            if name == "self" and owner:
                return ("class", owner)

            # Local variables / parameters / module globals win first
            typed = (
                local_types.get(name)
                or param_types.get(name)
                or self.module_globals.get(module, {}).get(name)
            )
            if typed:
                return ("class", typed)

            resolved = self._resolve_name(name, module, binding)
            if resolved and resolved[0] in ("class", "module"):
                return resolved

            return None

        if isinstance(node, ast.Attribute):

            # self.attr -> instance object type
            if (
                isinstance(node.value, ast.Name)
                and node.value.id == "self"
                and owner
            ):
                type_name = self.instance_object_types.get(owner, {}).get(
                    node.attr
                )
                return ("class", type_name) if type_name else None

            dotted = _dotted_name(node)
            if not dotted:
                return None

            resolved = (
                self._resolve_dotted(dotted, module, binding)
                if "." in dotted
                else self._resolve_name(dotted, module, binding)
            )
            if resolved and resolved[0] in ("class", "module"):
                return resolved

            # obj.field where obj is a typed local/class name
            parts = dotted.split(".")
            if len(parts) >= 2:
                head = self._resolve_name(parts[0], module, binding)
                if head and head[0] == "class":
                    type_name = self.instance_object_types.get(
                        head[1], {}
                    ).get(parts[1])
                    if type_name:
                        return ("class", type_name)

            return None

        if isinstance(node, ast.Call):
            # Temporary instance: Database().connect()
            type_name = self._constructor_type(
                node.func, module, binding, owner
            )
            if type_name:
                return ("class", type_name)

        return None

    def _resolve_call(self, call, caller, owner, module, binding,
                      local_types, param_types):

        func = call.func

        # ---- plain name call: f() ----
        if isinstance(func, ast.Name):

            resolved = self._resolve_name(func.id, module, binding)
            if not resolved:
                return

            kind, target = resolved

            if kind == "function":
                self._dep(self.function_dependencies, caller, target)

            elif kind == "class":
                if owner:
                    self._dep(self.class_dependencies, owner, target)
                else:
                    self._dep(
                        self.function_class_dependencies, caller, target
                    )

            return

        # ---- attribute call: x.y() ----
        if not isinstance(func, ast.Attribute):
            return

        attr = func.attr
        receiver = self._resolve_receiver(
            func.value, module, binding, local_types, param_types, owner
        )

        if not receiver:
            return

        kind, target = receiver

        if kind == "module":

            # module.Class() constructor or module.function()
            symbols = self.module_symbols.get(target, {})

            if attr in symbols.get("classes", {}):
                class_fq = symbols["classes"][attr]
                if owner:
                    self._dep(self.class_dependencies, owner, class_fq)
                else:
                    self._dep(
                        self.function_class_dependencies, caller, class_fq
                    )

            elif attr in symbols.get("functions", {}):
                self._dep(
                    self.function_dependencies, caller, f"{target}.{attr}"
                )

        elif kind == "class":

            owner_class = self._find_method_owner(target, attr)

            if owner_class:
                self._dep(
                    self.invocations, caller, f"{owner_class}.{attr}"
                )

            if owner:
                self._dep(self.class_dependencies, owner, target)
            else:
                self._dep(
                    self.function_class_dependencies, caller, target
                )

    def _process_function(self, node, caller, owner, module, binding):
        """Resolve calls and injections inside one function/method."""

        param_types = {}

        args = list(node.args.posonlyargs) + list(node.args.args) + \
            list(node.args.kwonlyargs)

        for arg in args:
            resolved = self._resolve_type_node(
                arg.annotation, module, binding
            )
            if resolved:
                param_types[arg.arg] = resolved[1]

        local_types = {}
        own = list(_own_nodes(node))

        # ---- pass 1: collect object types from assignments ----
        for child in own:

            if isinstance(child, ast.Assign):

                type_name = self._infer_value_type(
                    child.value, module, binding,
                    local_types, param_types, owner
                )

                if type_name:
                    for target in child.targets:
                        self._bind_target(
                            target, type_name, local_types, owner
                        )

            elif isinstance(child, ast.AnnAssign):

                type_name = None

                resolved = self._resolve_type_node(
                    child.annotation, module, binding
                )
                if resolved:
                    type_name = resolved[1]
                elif child.value is not None:
                    type_name = self._infer_value_type(
                        child.value, module, binding,
                        local_types, param_types, owner
                    )

                if type_name:
                    self._bind_target(
                        child.target, type_name, local_types, owner
                    )

        # ---- pass 2: resolve calls ----
        for child in own:

            if isinstance(child, ast.Call):
                self._resolve_call(
                    child, caller, owner, module, binding,
                    local_types, param_types
                )

    def _collect_module_globals(self, module, tree, binding):
        """Track module-level ``name = Class()`` / ``name: Class``."""

        for node in tree.body:

            if isinstance(node, ast.Assign):
                type_name = self._infer_value_type(
                    node.value, module, binding, {}, {}, None
                )
                if type_name:
                    for target in node.targets:
                        if isinstance(target, ast.Name):
                            self.module_globals[module][target.id] = type_name

            elif isinstance(node, ast.AnnAssign):
                resolved = self._resolve_type_node(
                    node.annotation, module, binding
                )
                if resolved and isinstance(node.target, ast.Name):
                    self.module_globals[module][node.target.id] = resolved[1]

    def _resolve_project(self):

        # Pass A: module-level globals for every file first, so that
        # functions in one file can see typed globals of another file
        # regardless of processing order.
        for module, info in self.files.items():

            tree = info.get("tree")
            if tree is None:
                continue

            self._collect_module_globals(
                module, tree, self.bindings[module]
            )

        # Pass B: classes, bases, injections and calls
        for module, info in self.files.items():

            tree = info.get("tree")
            if tree is None:
                continue

            binding = self.bindings[module]

            defs = _collect_defs(tree.body)

            # ---- class-level resolution ----
            for class_node, class_qname in defs["classes"]:

                class_fq = f"{module}.{class_qname}"

                self.class_inheritance[class_fq] = [
                    self._resolve_base(base, module, binding)
                    for base in class_node.bases
                ]

                # Field injection: ``attr: Type`` and ``attr = Type()``
                for item in class_node.body:

                    if (
                        isinstance(item, ast.AnnAssign)
                        and isinstance(item.target, ast.Name)
                    ):
                        resolved = self._resolve_type_node(
                            item.annotation, module, binding
                        )
                        type_name = resolved[1] if resolved else None

                        if type_name is None and item.value is not None:
                            type_name = self._infer_value_type(
                                item.value, module, binding, {}, {}, class_fq
                            )

                        if type_name:
                            self.instance_object_types[class_fq][
                                item.target.id
                            ] = type_name
                            self._dep(
                                self.class_dependencies, class_fq, type_name
                            )

                    elif isinstance(item, ast.Assign):
                        type_name = self._infer_value_type(
                            item.value, module, binding, {}, {}, class_fq
                        )
                        if type_name:
                            for target in item.targets:
                                if isinstance(target, ast.Name):
                                    self.instance_object_types[class_fq][
                                        target.id
                                    ] = type_name
                                    self._dep(
                                        self.class_dependencies,
                                        class_fq, type_name
                                    )

            # ---- function/method resolution ----
            for func_node, func_qname, is_method in defs["functions"]:

                caller = f"{module}.{func_qname}"

                if is_method:
                    owner_qname = func_qname.rsplit(".", 1)[0]
                    owner = f"{module}.{owner_qname}"
                else:
                    owner = None

                self._process_function(
                    func_node, caller, owner, module, binding
                )

    # -----------------------------------------------------------------
    # GRAPH / OUTPUT
    # -----------------------------------------------------------------

    def _entity_type(self, fqname):
        if fqname in self.classes:
            return "class"
        if fqname in self.functions:
            return "function"
        # method: "mod.Class.method" -> class part in self.classes
        class_part = fqname.rsplit(".", 1)[0]
        if class_part in self.classes:
            return "method"
        return "unknown"

    def _build_graph(self):

        nodes = {}
        edges = []

        def node(fq, type_, label=None, module=None):
            if fq not in nodes:
                nodes[fq] = {
                    "id": fq,
                    "type": type_,
                    "label": label or fq.rsplit(".", 1)[-1],
                    "module": module
                }

        for module, rel in self.modules.items():
            node(f"module:{module}", "module", module, module)

        for fq, info in self.classes.items():
            node(fq, "class", info["name"], info["module"])
            node(f"module:{info['module']}", "module", info["module"],
                 info["module"])

        for fq, info in self.functions.items():
            node(fq, "function", info["name"], info["module"])

        for caller in set(self.invocations) | set(self.function_dependencies):
            node(caller, self._entity_type(caller))

        for caller in set(self.class_dependencies):
            node(caller, "class")

        for caller in set(self.function_class_dependencies):
            node(caller, self._entity_type(caller))

        def edge(src, dst, type_):
            edges.append({"source": src, "target": dst, "type": type_})

        for module, deps in self.module_dependencies.items():
            for dep in deps:
                edge(f"module:{module}", f"module:{dep}", "imports")

        for class_fq, info in self.classes.items():
            edge(f"module:{info['module']}", class_fq, "defines")
            for method in self.methods_index.get(class_fq, set()):
                edge(class_fq, f"{class_fq}.{method}", "defines")

        for func_fq, info in self.functions.items():
            edge(f"module:{info['module']}", func_fq, "defines")

        for class_fq, bases in self.class_inheritance.items():
            for base in bases:
                edge(class_fq, base, "inherits")

        for class_fq, deps in self.class_dependencies.items():
            for dep in deps:
                edge(class_fq, dep, "depends_on")

        for caller, deps in self.function_dependencies.items():
            for dep in deps:
                edge(caller, dep, "calls")

        for caller, deps in self.function_class_dependencies.items():
            for dep in deps:
                edge(caller, dep, "uses_class")

        for caller, deps in self.invocations.items():
            for dep in deps:
                edge(caller, dep, "calls")

        return {"nodes": list(nodes.values()), "edges": edges}

    # -----------------------------------------------------------------
    # PUBLIC API
    # -----------------------------------------------------------------

    def analyze(self):

        self._discover_files()
        self._analyze_files()
        self._build_module_symbols()
        self._seed_merged_indexes()
        self._build_bindings()
        self._resolve_project()

        modules_out = {}
        for module, info in self.files.items():
            modules_out[module] = {
                "path": info["path"],
                "error": info.get("error"),
                "imports": info.get("imports", []),
                "module_dependencies": list(
                    self.module_dependencies.get(module, [])
                ),
                "unresolved_imports": self.bindings.get(module, {}).get(
                    "unresolved", []
                )
            }

        file_analyses = {
            module: info["analysis"]
            for module, info in self.files.items()
            if "analysis" in info
        }

        return {
            "project_path": str(self.root),
            "total_python_files": len(self.files),
            "analyzed_files": len(file_analyses),
            "warnings": self.warnings,
            "modules": modules_out,
            "module_dependencies": {
                m: list(d) for m, d in self.module_dependencies.items()
            },
            "circular_module_dependencies": _find_cycles(
                {m: list(d) for m, d in self.module_dependencies.items()}
            ),
            "module_globals": {
                m: dict(g) for m, g in self.module_globals.items()
            },
            "classes": self.classes,
            "functions": self.functions,
            "class_inheritance": {
                k: list(v) for k, v in self.class_inheritance.items()
            },
            "class_dependencies": {
                k: list(v) for k, v in self.class_dependencies.items()
            },
            "instance_object_types": {
                k: dict(v) for k, v in self.instance_object_types.items()
            },
            "function_dependencies": {
                k: list(v) for k, v in self.function_dependencies.items()
            },
            "function_class_dependencies": {
                k: list(v)
                for k, v in self.function_class_dependencies.items()
            },
            "invocations": {
                k: list(v) for k, v in self.invocations.items()
            },
            "file_analyses": file_analyses,
            "graph": self._build_graph()
        }


def analyze_project(project_path):
    """Analyze every Python file under ``project_path`` and resolve
    dependencies across file boundaries."""

    return ProjectAnalyzer(project_path).analyze()


if __name__ == "__main__":
    import json
    import sys

    if len(sys.argv) < 2:
        print("Usage: python project_analyzer.py <project_dir>")
        sys.exit(1)

    result = analyze_project(sys.argv[1])
    print(json.dumps(result, indent=2, default=str))
