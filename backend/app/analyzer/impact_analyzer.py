"""
Change impact analysis engine.

Combines AST-level change detection (``ast_diff``) with the
cross-file dependency graphs produced by ``project_analyzer`` to
identify which components are affected by a change and why.

Impact levels:
    0 - the changed entity itself
    1 - directly affected (calls/depends on/inherits from a change)
    2+ - indirectly affected (transitive dependents)

Deleted entities do not exist in the new version's dependency graph,
so their callers are looked up in the *old* version's graph instead.
"""

from collections import defaultdict, deque


# =====================================================================
# REVERSE DEPENDENCY GRAPH
# =====================================================================

_RELATION_PHRASES = {
    "calls": "calls",
    "uses_class": "uses class",
    "depends_on": "depends on",
    "inherits": "inherits from",
    "imports": "imports module",
}


def _reverse_graph(analysis):
    """Build {dependency: [(dependent, relation), ...]}.

    Module-level nodes use the ``module:<name>`` prefix.
    """

    rev = defaultdict(list)

    def add(dependency, dependent, relation):
        rev[dependency].append((dependent, relation))

    for caller, deps in analysis.get("invocations", {}).items():
        for dep in deps:
            add(dep, caller, "calls")

    for caller, deps in analysis.get("function_dependencies", {}).items():
        for dep in deps:
            add(dep, caller, "calls")

    for caller, deps in analysis.get(
        "function_class_dependencies", {}
    ).items():
        for dep in deps:
            add(dep, caller, "uses_class")

    for class_fq, deps in analysis.get("class_dependencies", {}).items():
        for dep in deps:
            add(dep, class_fq, "depends_on")

    for class_fq, bases in analysis.get("class_inheritance", {}).items():
        for base in bases:
            add(base, class_fq, "inherits")

    for module, deps in analysis.get("module_dependencies", {}).items():
        for dep in deps:
            add(f"module:{dep}", f"module:{module}", "imports")

    return rev


# =====================================================================
# ENTITY HELPERS
# =====================================================================

def _entity_type(fqname, analysis):
    if fqname.startswith("module:"):
        return "module"
    if fqname in analysis.get("classes", {}):
        return "class"
    if fqname in analysis.get("functions", {}):
        return "function"
    class_part = fqname.rsplit(".", 1)[0]
    if class_part in analysis.get("classes", {}):
        return "method"
    return "unknown"


def _entity_exists(fqname, analysis):
    if fqname.startswith("module:"):
        return fqname[7:] in analysis.get("module_dependencies", {}) or \
            fqname[7:] in analysis.get("modules", {})
    if fqname in analysis.get("classes", {}):
        return True
    if fqname in analysis.get("functions", {}):
        return True
    class_part = fqname.rsplit(".", 1)[0]
    return class_part in analysis.get("classes", {})


def _module_for_rel_path(rel_path):
    """Convert a relative file path to a dotted module name, matching
    project_analyzer's naming (pkg/__init__.py -> pkg)."""

    module = rel_path[:-3] if rel_path.endswith(".py") else rel_path
    module = module.replace("/", ".").replace("\\", ".")
    if module.endswith(".__init__"):
        module = module[:-9]
    return module


# =====================================================================
# SEED COLLECTION (from AST diff)
# =====================================================================

def _collect_seeds(ast_diff):
    """Extract changed entities from the AST comparison result.

    Returns (seeds_v2, deleted_seeds, changes):
      seeds_v2        - {fqname: None} entities changed/added (v2 names)
      deleted_seeds   - [fqname] entities deleted (v1 names)
      changes         - list of human-readable change records
    """

    seeds_v2 = {}
    deleted_seeds = []
    changes = []

    for rel_path, file_diff in ast_diff.get("files", {}).items():

        if file_diff.get("status") == "error":
            continue

        module = _module_for_rel_path(rel_path)

        for kind in ("functions", "methods"):
            bucket = file_diff.get(kind, {})

            for name in bucket.get("added", []):
                fq = f"{module}.{name}"
                seeds_v2[fq] = "added"
                changes.append({
                    "entity": fq, "type": _kind_to_type(kind),
                    "change": "added", "file": rel_path, "module": module
                })

            for name in bucket.get("deleted", []):
                fq = f"{module}.{name}"
                deleted_seeds.append(fq)
                changes.append({
                    "entity": fq, "type": _kind_to_type(kind),
                    "change": "deleted", "file": rel_path, "module": module
                })

            for name in bucket.get("modified", []):
                fq = f"{module}.{name}"
                seeds_v2[fq] = "modified"
                changes.append({
                    "entity": fq, "type": _kind_to_type(kind),
                    "change": "modified", "file": rel_path, "module": module
                })

        for class_entry in file_diff.get("classes", {}).get("added", []):
            fq = f"{module}.{class_entry}"
            seeds_v2[fq] = "added"
            changes.append({
                "entity": fq, "type": "class", "change": "added",
                "file": rel_path, "module": module
            })

        for class_entry in file_diff.get("classes", {}).get("deleted", []):
            fq = f"{module}.{class_entry}"
            deleted_seeds.append(fq)
            changes.append({
                "entity": fq, "type": "class", "change": "deleted",
                "file": rel_path, "module": module
            })

        for class_entry in file_diff.get("classes", {}).get("modified", []):
            fq = f"{module}.{class_entry['class']}"
            seeds_v2[fq] = "modified"
            changes.append({
                "entity": fq, "type": "class", "change": "modified",
                "file": rel_path, "module": module,
                "details": {
                    k: v for k, v in class_entry.items()
                    if k != "class" and v
                }
            })

        if file_diff.get("module_level_changed"):
            module_node = f"module:{module}"
            seeds_v2[module_node] = "modified"
            changes.append({
                "entity": module_node, "type": "module",
                "change": "module_level_modified",
                "file": rel_path, "module": module
            })

    return seeds_v2, deleted_seeds, changes


def _kind_to_type(kind):
    return "function" if kind == "functions" else "method"


# =====================================================================
# BFS PROPAGATION
# =====================================================================

def _bfs_levels(rev_graph, seeds):
    """Multi-source BFS. seeds: {entity: level}. Returns {entity: level}
    for every reachable node (seeds included)."""

    dist = dict(seeds)
    queue = deque(seeds.items())

    while queue:
        current, level = queue.popleft()

        for dependent, _relation in rev_graph.get(current, []):
            new_level = level + 1
            if dependent not in dist or dist[dependent] > new_level:
                dist[dependent] = new_level
                queue.append((dependent, new_level))

    return dist


def _collect_reasons(rev_graph, dist, extra_reasons=None):
    """For every affected entity, gather explanation strings from
    predecessors exactly one level above it."""

    reasons = defaultdict(list)

    if extra_reasons:
        for entity, rs in extra_reasons.items():
            reasons[entity].extend(rs)

    for dependency, edges in rev_graph.items():
        dep_level = dist.get(dependency)
        if dep_level is None:
            continue

        for dependent, relation in edges:
            if dist.get(dependent) == dep_level + 1:
                phrase = _RELATION_PHRASES.get(relation, relation)
                reason = f"{phrase} {dependency}"
                if reason not in reasons[dependent] and \
                        len(reasons[dependent]) < 5:
                    reasons[dependent].append(reason)

    return reasons


# =====================================================================
# PUBLIC API
# =====================================================================

def compute_impact(ast_diff, analysis_v1, analysis_v2):
    """Compute the impact report.

    Parameters
    ----------
    ast_diff      : output of services.analysis_service.compare_versions_ast
    analysis_v1   : output of project_analyzer.analyze_project (old version)
    analysis_v2   : output of project_analyzer.analyze_project (new version)
    """

    rev_v1 = _reverse_graph(analysis_v1)
    rev_v2 = _reverse_graph(analysis_v2)

    seeds_v2, deleted_seeds, changes = _collect_seeds(ast_diff)

    # BFS over the NEW version's graph from changed/added entities
    dist = _bfs_levels(rev_v2, {seed: 0 for seed in seeds_v2})

    # Deleted entities: find their callers in the OLD version's graph,
    # then continue propagation in the new graph from those callers.
    extra_reasons = defaultdict(list)
    deleted_caller_seeds = {}

    for deleted in deleted_seeds:
        for caller, relation in rev_v1.get(deleted, []):
            if not _entity_exists(caller, analysis_v2):
                continue  # caller was also deleted
            phrase = _RELATION_PHRASES.get(relation, relation)
            extra_reasons[caller].append(
                f"{phrase} deleted {deleted}"
            )
            deleted_caller_seeds[caller] = 1

    if deleted_caller_seeds:
        # Merge: BFS from deleted-callers may reach nodes already in
        # dist; keep the smaller level.
        caller_dist = _bfs_levels(rev_v2, deleted_caller_seeds)
        for entity, level in caller_dist.items():
            if entity not in dist or dist[entity] > level:
                dist[entity] = level

    reasons = _collect_reasons(rev_v2, dist, extra_reasons)

    # ---- build affected list (level >= 1) ----
    affected = []
    for entity, level in sorted(
        dist.items(), key=lambda kv: (kv[1], kv[0])
    ):
        if level == 0:
            continue

        analysis_for_type = (
            analysis_v2 if _entity_exists(entity, analysis_v2)
            else analysis_v1
        )

        entity_reasons = list(reasons.get(entity, []))
        # Entities reached only through deleted-seed callers still get
        # their v2 reasons; the deleted-seed reason lives on the caller.

        affected.append({
            "entity": entity,
            "type": _entity_type(entity, analysis_for_type),
            "level": level,
            "impact": "direct" if level == 1 else "indirect",
            "reasons": entity_reasons[:5]
        })

    # ---- summary ----
    direct = sum(1 for a in affected if a["impact"] == "direct")
    indirect = sum(1 for a in affected if a["impact"] == "indirect")

    affected_modules = sorted({
        a["entity"].split(".")[0] if not a["entity"].startswith("module:")
        else a["entity"][7:]
        for a in affected
    })

    return {
        "summary": {
            "changed_entities": len(seeds_v2) + len(deleted_seeds),
            "affected_total": len(affected),
            "directly_affected": direct,
            "indirectly_affected": indirect,
            "affected_modules": len(affected_modules)
        },
        "changes": changes,
        "affected": affected,
        "affected_modules": affected_modules
    }
