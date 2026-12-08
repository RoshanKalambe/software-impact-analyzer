"""
AST-level change detection between two versions of Python source files.

Complements the SHA-256 whole-file comparison in
``services.comparison_services`` by identifying *which* functions,
methods and class structures changed inside modified files.

Entity fingerprints are ``sha256(ast.dump(node, include_attributes=False))``
so that formatting and line-number differences do not count as changes.
"""

import ast
import hashlib
from pathlib import Path

try:
    from app.analyzer.project_analyzer import _collect_defs
except ImportError:  # pragma: no cover - allows running as a script
    from project_analyzer import _collect_defs


HASH_LENGTH = 16


def _fingerprint(dump_text):
    return hashlib.sha256(
        dump_text.encode("utf-8")
    ).hexdigest()[:HASH_LENGTH]


def _node_hash(node):
    return _fingerprint(ast.dump(node, include_attributes=False))


def _class_attributes(class_node):
    """Class-level attributes: {name: fingerprint}.

    Covers ``attr = value`` and ``attr: annotation`` forms. The
    fingerprint includes the value (or annotation) AST so that changing
    an attribute's value or type is detected.
    """

    attributes = {}

    for item in class_node.body:

        targets = []
        value = None
        annotation = None

        if isinstance(item, ast.Assign):
            targets = item.targets
            value = item.value

        elif isinstance(item, ast.AnnAssign):
            targets = [item.target]
            value = item.value
            annotation = item.annotation

        for target in targets:
            if not isinstance(target, ast.Name):
                continue

            parts = []
            if value is not None:
                parts.append(ast.dump(value, include_attributes=False))
            if annotation is not None:
                parts.append(
                    "|" + ast.dump(annotation, include_attributes=False)
                )

            attributes[target.id] = _fingerprint("".join(parts))

    return attributes


def extract_structure(source_code):
    """Extract a comparable structure map from Python source code.

    Returns::

        {
          "classes":  {qualified_name: {"bases": [...], "attributes": {...}}},
          "functions": {qualified_name: fingerprint},
          "methods":   {qualified_name: fingerprint}
        }

    Raises SyntaxError if the source cannot be parsed.
    """

    tree = ast.parse(source_code)
    defs = _collect_defs(tree.body)

    # Module-level statements (imports, top-level assignments, calls,
    # ``if __name__`` blocks ...) are not part of any function/method
    # fingerprint, so they get their own fingerprint.
    module_parts = [
        ast.dump(node, include_attributes=False)
        for node in tree.body
        if not isinstance(
            node,
            (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)
        )
    ]
    module_level = (
        _fingerprint("\n".join(module_parts)) if module_parts else None
    )

    classes = {}
    functions = {}
    methods = {}

    for class_node, qname in defs["classes"]:

        classes[qname] = {
            "bases": [
                ast.dump(base, include_attributes=False)
                for base in class_node.bases
            ],
            "attributes": _class_attributes(class_node)
        }

    for func_node, qname, is_method in defs["functions"]:

        fingerprint = _node_hash(func_node)

        if is_method:
            methods[qname] = fingerprint
        else:
            functions[qname] = fingerprint

    return {
        "module_level": module_level,
        "classes": classes,
        "functions": functions,
        "methods": methods
    }


# =====================================================================
# DIFFING
# =====================================================================

def _map_diff(old_map, new_map):
    """Diff two {name: fingerprint} maps."""

    old_keys = set(old_map)
    new_keys = set(new_map)

    return {
        "added": sorted(new_keys - old_keys),
        "deleted": sorted(old_keys - new_keys),
        "modified": sorted(
            key for key in old_keys & new_keys
            if old_map[key] != new_map[key]
        ),
        "unchanged": sorted(
            key for key in old_keys & new_keys
            if old_map[key] == new_map[key]
        )
    }


def _class_method_names(class_qname, methods_map):
    """Direct method names of a class, derived from qualified method keys.

    ``Outer.Inner.m`` belongs to ``Outer.Inner`` but not to ``Outer``.
    """

    prefix = f"{class_qname}."
    result = {}

    for key, fingerprint in methods_map.items():
        if key.startswith(prefix):
            remainder = key[len(prefix):]
            if "." not in remainder:
                result[remainder] = fingerprint

    return result


def _diff_classes(old_classes, new_classes, old_methods, new_methods):
    """Compare class structures between two file versions."""

    old_keys = set(old_classes)
    new_keys = set(new_classes)

    added = sorted(new_keys - old_keys)
    deleted = sorted(old_keys - new_keys)
    modified = []
    unchanged = []

    for qname in sorted(old_keys & new_keys):

        old_cls = old_classes[qname]
        new_cls = new_classes[qname]

        old_bases = set(old_cls["bases"])
        new_bases = set(new_cls["bases"])

        old_attrs = old_cls["attributes"]
        new_attrs = new_cls["attributes"]

        old_attr_keys = set(old_attrs)
        new_attr_keys = set(new_attrs)

        # Method changes inside this class
        old_m = _class_method_names(qname, old_methods)
        new_m = _class_method_names(qname, new_methods)
        method_diff = _map_diff(old_m, new_m)

        changes = {
            "bases_added": sorted(new_bases - old_bases),
            "bases_removed": sorted(old_bases - new_bases),
            "attributes_added": sorted(new_attr_keys - old_attr_keys),
            "attributes_removed": sorted(old_attr_keys - new_attr_keys),
            "attributes_modified": sorted(
                name for name in old_attr_keys & new_attr_keys
                if old_attrs[name] != new_attrs[name]
            ),
            "methods_added": method_diff["added"],
            "methods_removed": method_diff["deleted"],
            "methods_modified": method_diff["modified"]
        }

        has_changes = any(changes.values())

        if has_changes:
            modified.append({"class": qname, **changes})
        else:
            unchanged.append(qname)

    return {
        "added": added,
        "deleted": deleted,
        "modified": modified,
        "unchanged": unchanged
    }


def _empty_diff(keys, kind):
    """Build an all-added or all-deleted diff for a new/deleted file."""

    return {
        "added" if kind == "added" else "deleted": sorted(keys),
        "deleted" if kind == "added" else "added": [],
        "modified": [],
        "unchanged": []
    }


def diff_structures(old_structure, new_structure):
    """Diff two extract_structure() results (both present)."""

    return {
        "module_level_changed": (
            old_structure["module_level"]
            != new_structure["module_level"]
        ),
        "functions": _map_diff(
            old_structure["functions"], new_structure["functions"]
        ),
        "methods": _map_diff(
            old_structure["methods"], new_structure["methods"]
        ),
        "classes": _diff_classes(
            old_structure["classes"],
            new_structure["classes"],
            old_structure["methods"],
            new_structure["methods"]
        )
    }


def compare_file_pair(file_path_v1, file_path_v2, rel_path):
    """Compare one Python file between two versions.

    Exactly one of ``file_path_v1`` / ``file_path_v2`` may be None
    (added/deleted file); both present means modified.
    """

    result = {"file": rel_path}

    try:
        old_structure = None
        new_structure = None

        if file_path_v1 is not None:
            source1 = Path(file_path_v1).read_text(
                encoding="utf-8", errors="replace"
            )
            old_structure = extract_structure(source1)

        if file_path_v2 is not None:
            source2 = Path(file_path_v2).read_text(
                encoding="utf-8", errors="replace"
            )
            new_structure = extract_structure(source2)

    except SyntaxError as error:
        result["status"] = "error"
        result["error"] = str(error)
        return result
    except OSError as error:
        result["status"] = "error"
        result["error"] = str(error)
        return result

    if old_structure is None:
        result["status"] = "added"
        result["module_level_changed"] = (
            new_structure["module_level"] is not None
        )
        result["functions"] = _empty_diff(
            new_structure["functions"], "added"
        )
        result["methods"] = _empty_diff(
            new_structure["methods"], "added"
        )
        result["classes"] = {
            "added": sorted(new_structure["classes"]),
            "deleted": [],
            "modified": [],
            "unchanged": []
        }

    elif new_structure is None:
        result["status"] = "deleted"
        result["module_level_changed"] = (
            old_structure["module_level"] is not None
        )
        result["functions"] = _empty_diff(
            old_structure["functions"], "deleted"
        )
        result["methods"] = _empty_diff(
            old_structure["methods"], "deleted"
        )
        result["classes"] = {
            "added": [],
            "deleted": sorted(old_structure["classes"]),
            "modified": [],
            "unchanged": []
        }

    else:
        result["status"] = "modified"
        result.update(diff_structures(old_structure, new_structure))

    return result
