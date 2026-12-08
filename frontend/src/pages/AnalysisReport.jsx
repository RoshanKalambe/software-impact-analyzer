import { useEffect, useState } from "react";
import { useParams, Link } from "react-router-dom";
import { Printer, ArrowLeft } from "lucide-react";
import Breadcrumb from "../components/Breadcrumb";
import SkeletonTable from "../components/Skeleton";
import { toast } from "../components/Toast";
import { getAnalysis } from "../api/endpoints";

const RISK_COLORS = { low: "#22c55e", medium: "#eab308", high: "#f97316", critical: "#ef4444" };
const CHANGE_BADGE = { added: "added", deleted: "deleted", modified: "modified" };

export default function AnalysisReport() {
    const { projectId, analysisId } = useParams();
    const [record, setRecord] = useState(null);
    const [loading, setLoading] = useState(true);

    useEffect(() => {
        getAnalysis(projectId, analysisId)
            .then((r) => setRecord(r.data))
            .catch(() => toast.error("Failed to load analysis report."))
            .finally(() => setLoading(false));
    }, [projectId, analysisId]);

    if (loading) return <SkeletonTable rows={8} cols={4} />;
    if (!record) return <p className="error">Report not found.</p>;

    const result = record.result || {};
    const impact = result.impact || {};
    const prediction = result.prediction || {};
    const summary = impact.summary || {};
    const astSummary = (result.ast_changes || {}).summary || {};
    const riskColor = RISK_COLORS[(record.risk_level || "").toLowerCase()] || "#a7c7e7";

    return (
        <div className="report-page">
            <div className="no-print">
                <Breadcrumb items={[
                    { label: "Analysis History", to: "/analyses" },
                    { label: `Report #${record.id}` },
                ]} />
                <div className="page-header">
                    <div>
                        <h1>Analysis Report</h1>
                        <p className="page-subtitle">
                            {record.created_at ? new Date(record.created_at).toLocaleString() : ""}
                        </p>
                    </div>
                    <div className="page-actions">
                        <button className="btn primary" onClick={() => window.print()}>
                            <Printer size={15} /> Print / Save as PDF
                        </button>
                        <Link className="btn ghost" to={`/projects/${projectId}`}>
                            <ArrowLeft size={15} /> Back to project
                        </Link>
                    </div>
                </div>
            </div>

            <div className="report-sheet card">
                {/* Header */}
                <div className="report-header">
                    <div>
                        <div className="report-title">Software Change Impact Report</div>
                        <div className="muted" style={{ fontSize: 13 }}>
                            Project #{record.project_id} · Analysis #{record.id}
                        </div>
                    </div>
                    <div className="report-badge" style={{ borderColor: riskColor, color: riskColor }}>
                        {record.risk_level} · {record.risk_score}/100
                    </div>
                </div>

                {/* Meta */}
                <table className="table report-meta">
                    <tbody>
                        <tr>
                            <td className="muted">Compared Versions</td>
                            <td><strong>v{record.version_1_number}</strong> → <strong>v{record.version_2_number}</strong></td>
                            <td className="muted">Analysis Date</td>
                            <td>{record.created_at ? new Date(record.created_at).toLocaleString() : "-"}</td>
                        </tr>
                        <tr>
                            <td className="muted">Changed Entities</td>
                            <td>{record.changed_entities}</td>
                            <td className="muted">Affected Components</td>
                            <td>{record.affected_total} ({summary.directly_affected || 0} direct, {summary.indirectly_affected || 0} indirect)</td>
                        </tr>
                    </tbody>
                </table>

                {/* Risk factors */}
                <h3 className="report-section">Risk Assessment</h3>
                <div className="report-gauge">
                    <div
                        className="report-score"
                        style={{ borderColor: riskColor, color: riskColor }}
                    >
                        {record.risk_score}
                    </div>
                    <div>
                        <div style={{ fontWeight: 600 }}>{record.risk_level} Risk</div>
                        <div className="muted" style={{ fontSize: 12.5 }}>
                            Score computed from blast radius, dependency depth, change volume,
                            breaking changes and centrality.
                        </div>
                    </div>
                </div>

                {(prediction.factors || []).length > 0 && (
                    <table className="table" style={{ marginTop: 14 }}>
                        <thead><tr><th>Factor</th><th>Weight</th><th>Explanation</th></tr></thead>
                        <tbody>
                            {prediction.factors.map((f) => (
                                <tr key={f.factor}>
                                    <td>{f.factor.replace(/_/g, " ")}</td>
                                    <td>+{f.weight}</td>
                                    <td>{f.explanation}</td>
                                </tr>
                            ))}
                        </tbody>
                    </table>
                )}

                {(prediction.recommendations || []).length > 0 && (
                    <>
                        <h3 className="report-section">Recommendations</h3>
                        <ul className="rec-list">
                            {prediction.recommendations.map((r, i) => <li key={i}>{r}</li>)}
                        </ul>
                    </>
                )}

                {/* Changes */}
                <h3 className="report-section">Entity Changes</h3>
                {(impact.changes || []).length === 0 ? (
                    <p className="muted">No function/method/class-level changes detected.</p>
                ) : (
                    <table className="table">
                        <thead><tr><th>Entity</th><th>Type</th><th>Change</th><th>File</th></tr></thead>
                        <tbody>
                            {impact.changes.map((c, i) => (
                                <tr key={i}>
                                    <td><code>{c.entity}</code></td>
                                    <td>{c.type}</td>
                                    <td><span className={`badge ${CHANGE_BADGE[c.change] || ""}`}>{c.change}</span></td>
                                    <td><code>{c.file}</code></td>
                                </tr>
                            ))}
                        </tbody>
                    </table>
                )}

                {/* AST summary */}
                <h3 className="report-section">AST Change Summary</h3>
                <div className="cards" style={{ margin: "0 0 8px" }}>
                    {[
                        ["Functions +", astSummary.functions_added], ["Functions −", astSummary.functions_deleted], ["Functions ~", astSummary.functions_modified],
                        ["Methods +", astSummary.methods_added], ["Methods −", astSummary.methods_deleted], ["Methods ~", astSummary.methods_modified],
                        ["Classes +", astSummary.classes_added], ["Classes −", astSummary.classes_deleted], ["Classes ~", astSummary.classes_modified],
                    ].map(([label, val]) => (
                        <div className="card" key={label} style={{ minWidth: 100, padding: "10px 14px" }}>
                            <div className="card-label">{label}</div>
                            <div className="card-value" style={{ fontSize: 18 }}>{val ?? 0}</div>
                        </div>
                    ))}
                </div>

                {/* Affected components */}
                <h3 className="report-section">Affected Components</h3>
                {(impact.affected || []).length === 0 ? (
                    <p className="muted">No affected components.</p>
                ) : (
                    <table className="table">
                        <thead><tr><th>Entity</th><th>Type</th><th>Level</th><th>Impact</th><th>Reasons</th></tr></thead>
                        <tbody>
                            {impact.affected.map((a) => (
                                <tr key={a.entity}>
                                    <td><code>{a.entity}</code></td>
                                    <td>{a.type}</td>
                                    <td>L{a.level}</td>
                                    <td><span className={`badge ${a.impact === "direct" ? "added" : "modified"}`}>{a.impact}</span></td>
                                    <td>
                                        <ul className="reason-list">
                                            {(a.reasons || []).map((r, i) => <li key={i}>{r}</li>)}
                                        </ul>
                                    </td>
                                </tr>
                            ))}
                        </tbody>
                    </table>
                )}

                <p className="muted" style={{ marginTop: 24, fontSize: 12 }}>
                    Generated by Software Impact Analyzer · Based on AST-level dependency analysis.
                    Scores are rule-based estimates, not guarantees.
                </p>
            </div>
        </div>
    );
}
