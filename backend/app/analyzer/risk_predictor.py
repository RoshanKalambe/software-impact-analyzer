"""
Explainable, rule-based impact risk prediction.

Scores a change set from 0-100 using transparent factors and maps the
result to Low / Medium / High / Critical. No machine learning - every
point of the score is attributable to a named factor.
"""

from app.analyzer.impact_analyzer import _reverse_graph


RISK_LEVELS = [
    (76, "Critical"),
    (46, "High"),
    (21, "Medium"),
    (0, "Low"),
]

MAX_SCORE = 100


def _risk_level(score):
    for threshold, level in RISK_LEVELS:
        if score >= threshold:
            return level
    return "Low"


def _affected_weight(count):
    if count <= 0:
        return 0, "no components affected"
    if count == 1:
        return 4, "1 component affected"
    if count <= 3:
        return 10, f"{count} components affected"
    if count <= 6:
        return 16, f"{count} components affected"
    if count <= 15:
        return 24, f"{count} components affected"
    if count <= 40:
        return 36, f"{count} components affected"
    return 48, f"{count} components affected"


def _depth_weight(max_level):
    if max_level <= 1:
        return 0, "impact does not propagate beyond direct callers"
    if max_level == 2:
        return 6, "impact reaches second-level dependents"
    return 12, f"impact reaches level-{max_level} dependents (deep chain)"


def _change_volume_weight(count):
    if count <= 1:
        return 0, "single entity changed"
    if count <= 4:
        return 8, f"{count} entities changed"
    if count <= 10:
        return 14, f"{count} entities changed"
    return 22, f"{count} entities changed"


def _deleted_weight(deleted_count):
    if deleted_count <= 0:
        return 0, "no entities deleted"
    return 12, f"{deleted_count} entities deleted (breaking-change risk)"


def _class_change_weight(class_changes):
    if class_changes <= 0:
        return 0, "no class-level changes"
    return 8, f"{class_changes} class(es) added/deleted/structurally modified"


def _module_level_weight(file_count):
    if file_count <= 0:
        return 0, "no module-level code changes"
    capped = min(file_count, 2)
    return 4 * capped, (
        f"module-level code changed in {file_count} file(s)"
    )


def _fan_in_weight(max_fan_in):
    if max_fan_in <= 1:
        return 0, "changed entities have few dependents"
    if max_fan_in <= 2:
        return 4, f"a changed entity has {max_fan_in} direct dependents"
    if max_fan_in <= 5:
        return 8, f"a changed entity has {max_fan_in} direct dependents"
    return 12, f"a changed entity has {max_fan_in} direct dependents (high fan-in)"


def _build_recommendations(impact, ast_diff):
    recommendations = []

    deleted = [
        c for c in impact.get("changes", [])
        if c["change"] == "deleted"
    ]
    if deleted:
        recommendations.append(
            f"{len(deleted)} entit"
            f"{'y was' if len(deleted) == 1 else 'ies were'} deleted - "
            "verify every former call site has been updated or removed."
        )

    indirect = [
        a for a in impact.get("affected", [])
        if a["impact"] == "indirect"
    ]
    if indirect:
        recommendations.append(
            f"{len(indirect)} components are affected indirectly - "
            "review the dependency chain before deploying."
        )

    class_changes = [
        c for c in impact.get("changes", []) if c["type"] == "class"
    ]
    if class_changes:
        recommendations.append(
            "Class-level changes detected - check subclasses, "
            "injection sites and serialization/API contracts."
        )

    module_level_files = [
        f for f, fd in ast_diff.get("files", {}).items()
        if fd.get("module_level_changed")
    ]
    if module_level_files:
        recommendations.append(
            "Module-level code changed in "
            f"{len(module_level_files)} file(s) - review top-level "
            "statements, imports and startup logic."
        )

    if not recommendations:
        recommendations.append(
            "No significant risk factors detected - standard review "
            "is sufficient."
        )

    return recommendations


def predict_impact(impact, analysis_v2, ast_diff=None):
    """Compute an explainable risk assessment.

    Parameters
    ----------
    impact       : output of impact_analyzer.compute_impact
    analysis_v2  : output of project_analyzer.analyze_project (new version)
    ast_diff     : output of compare_versions_ast (optional, used for
                   module-level change details)
    """

    ast_diff = ast_diff or {}
    summary = impact.get("summary", {})

    # ---- gather metrics ----
    affected_total = summary.get("affected_total", 0)
    max_level = max(
        (a["level"] for a in impact.get("affected", [])), default=0
    )
    changed_entities = len(impact.get("changes", []))
    deleted_count = sum(
        1 for c in impact.get("changes", [])
        if c["change"] == "deleted"
    )
    class_changes = sum(
        1 for c in impact.get("changes", [])
        if c["type"] == "class"
    )
    module_level_files = sum(
        1 for fd in ast_diff.get("files", {}).values()
        if fd.get("module_level_changed")
    )

    # Fan-in: how many components directly depend on each changed
    # entity in the NEW version's graph.
    rev_v2 = _reverse_graph(analysis_v2)
    max_fan_in = 0
    fan_in_details = {}

    for change in impact.get("changes", []):
        entity = change["entity"]
        fan_in = len(rev_v2.get(entity, []))
        fan_in_details[entity] = fan_in
        max_fan_in = max(max_fan_in, fan_in)

    # ---- score ----
    factors = []
    score = 0

    for name, (weight, explanation) in [
        ("affected_components",
         _affected_weight(affected_total)),
        ("dependency_depth",
         _depth_weight(max_level)),
        ("change_volume",
         _change_volume_weight(changed_entities)),
        ("deleted_entities",
         _deleted_weight(deleted_count)),
        ("class_changes",
         _class_change_weight(class_changes)),
        ("module_level_changes",
         _module_level_weight(module_level_files)),
        ("centrality",
         _fan_in_weight(max_fan_in)),
    ]:
        score += weight
        factors.append({
            "factor": name,
            "weight": weight,
            "explanation": explanation
        })

    score = min(score, MAX_SCORE)

    return {
        "risk_score": score,
        "risk_level": _risk_level(score),
        "factors": factors,
        "fan_in": fan_in_details,
        "recommendations": _build_recommendations(impact, ast_diff)
    }
