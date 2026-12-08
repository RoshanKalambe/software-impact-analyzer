import { useEffect, useState } from "react";
import { useParams, useSearchParams, Link } from "react-router-dom";
import { Radar, FileWarning, Layers } from "lucide-react";
import VersionSelect from "../components/VersionSelect";
import Breadcrumb from "../components/Breadcrumb";
import ProjectNav from "../components/ProjectNav";
import SkeletonTable from "../components/Skeleton";
import EmptyState from "../components/EmptyState";
import { toast } from "../components/Toast";
import { getVersions, getImpact } from "../api/endpoints";

const RISK_COLORS = { low: "#22c55e", medium: "#eab308", high: "#f97316", critical: "#ef4444" };
const LEVEL_STYLES = { direct: "added", indirect: "modified" };

function RiskGauge({ score, level }) {
    const color = RISK_COLORS[level.toLowerCase()] || "#a7c7e7";
    const radius = 52;
    const circumference = 2 * Math.PI * radius;
    const offset = circumference * (1 - Math.min(score, 100) / 100);
    return (
        <div className="risk-gauge">
            <div className="gauge-center">
                <svg width="140" height="140" className="gauge-ring">
                    <circle className="gauge-track" cx="70" cy="70" r={radius} />
                    <circle
                        cx="70" cy="70" r={radius}
                        stroke={color}
                        strokeDasharray={circumference}
                        strokeDashoffset={offset}
                        strokeLinecap="round"
                        transform="rotate(-90 70 70)"
                    />
                    <text x="70" y="66" textAnchor="middle" className="gauge-value">{score}</text>
                    <text x="70" y="84" textAnchor="middle" style={{ fontSize: 10, fill: "#b8c5d6", fontFamily: "Inter, sans-serif", textTransform: "uppercase", letterSpacing: 1 }}>
                        / 100
                    </text>
                </svg>
                <span className={`badge risk-${level.toLowerCase()}`} style={{ marginTop: -18 }}>{level}</span>
            </div>
            <div>
                <div className="gauge-label">Impact Risk Score</div>
                <p className="muted" style={{ fontSize: 13, maxWidth: 340, marginTop: 8 }}>
                    Computed from {""}
                    {score <= 20 ? "minimal" : score <= 45 ? "moderate" : score <= 75 ? "significant" : "severe"}{" "}
                    blast radius, dependency depth, change volume and breaking-change risk.
                </p>
            </div>
        </div>
    );
}

export default function Impact() {
    const { projectId } = useParams();
    const [params, setParams] = useSearchParams();
    const [versions, setVersions] = useState([]);
    const [projectName, setProjectName] = useState("");
    const [v1, setV1] = useState(params.get("v1") ? Number(params.get("v1")) : null);
    const [v2, setV2] = useState(params.get("v2") ? Number(params.get("v2")) : null);
    const [result, setResult] = useState(null);
    const [loading, setLoading] = useState(false);
    const [error, setError] = useState("");
    const [impactFilter, setImpactFilter] = useState("all");

    useEffect(() => {
        getVersions(projectId).then((r) => {
            setVersions(r.data.versions);
            setProjectName(r.data.project_name || "");
        }).catch(() => {});
    }, [projectId]);

    const run = async () => {
        if (!v1 || !v2) return setError("Select two versions.");
        if (v1 === v2) return setError("Select two different versions.");
        setLoading(true);
        setError("");
        setResult(null);
        setParams({ v1: String(v1), v2: String(v2) });
        try {
            const r = await getImpact(projectId, v1, v2);
            setResult(r.data.result);
            if (r.data.result.impact.summary.affected_total > 0) {
                toast.info(`Impact analysis complete — ${r.data.result.prediction.risk_level} risk.`);
            }
        } catch (err) {
            const msg = err.response?.data?.detail || "Impact analysis failed.";
            setError(msg);
            toast.error(msg);
        } finally {
            setLoading(false);
        }
    };

    const risk = result?.prediction;
    const summary = result?.impact?.summary;
    const maxLevel = result?.impact?.affected?.reduce((m, a) => Math.max(m, a.level), 0) || 0;
    const affected = (result?.impact?.affected || []).filter(
        (a) => impactFilter === "all" || a.impact === impactFilter
    );

    return (
        <div>
            <Breadcrumb items={[{ label: "Projects", to: "/projects" }, { label: projectName || `Project #${projectId}`, to: `/projects/${projectId}` }, { label: "Impact" }]} />
            <ProjectNav projectId={projectId} projectName={projectName} />
            <h1>Impact Analysis</h1>
            <div className="card form inline">
                <VersionSelect versions={versions} value={v1} onChange={setV1} label="Version 1 (old)" />
                <VersionSelect versions={versions} value={v2} onChange={setV2} label="Version 2 (new)" />
                <button className="btn primary" onClick={run} disabled={loading}>
                    <Radar size={15} /> {loading ? "Analyzing..." : "Analyze Impact"}
                </button>
            </div>
            {error && <p className="error">{error}</p>}
            {loading && <SkeletonTable rows={5} cols={5} />}

            {risk && !loading && (
                <>
                    <div className="card" style={{ marginTop: 8 }}>
                        <RiskGauge score={risk.risk_score} level={risk.risk_level} />
                    </div>

                    <div className="cards">
                        <div className="card">
                            <div className="card-label">Directly Affected</div>
                            <div className="card-value" style={{ color: "var(--high)" }}>{summary.directly_affected}</div>
                        </div>
                        <div className="card">
                            <div className="card-label">Indirectly Affected</div>
                            <div className="card-value" style={{ color: "var(--medium)" }}>{summary.indirectly_affected}</div>
                        </div>
                        <div className="card">
                            <div className="card-label">Changed Entities</div>
                            <div className="card-value">{summary.changed_entities}</div>
                        </div>
                        <div className="card">
                            <div className="card-label">Max Depth</div>
                            <div className="card-value"><Layers size={18} style={{ verticalAlign: -3 }} /> L{maxLevel}</div>
                        </div>
                    </div>

                    <h2>Risk Factors</h2>
                    <table className="table">
                        <thead><tr><th>Factor</th><th>Weight</th><th>Explanation</th></tr></thead>
                        <tbody>
                            {risk.factors.map((f) => (
                                <tr key={f.factor}>
                                    <td>{f.factor.replace(/_/g, " ")}</td>
                                    <td><span className="badge info">+{f.weight}</span></td>
                                    <td>{f.explanation}</td>
                                </tr>
                            ))}
                        </tbody>
                    </table>

                    {risk.recommendations?.length > 0 && (
                        <>
                            <h2>Recommendations</h2>
                            <ul className="rec-list">
                                {risk.recommendations.map((r, i) => <li key={i}>{r}</li>)}
                            </ul>
                        </>
                    )}
                </>
            )}

            {result && !loading && (
                <>
                    <h2>Changes</h2>
                    {result.impact.changes.length === 0 ? (
                        <EmptyState icon={<FileWarning size={30} />} title="No entity changes" message="No functions, methods or classes were added, deleted or modified between these versions." />
                    ) : (
                        <table className="table">
                            <thead><tr><th>Entity</th><th>Type</th><th>Change</th><th>File</th></tr></thead>
                            <tbody>
                                {result.impact.changes.map((c, i) => (
                                    <tr key={i}>
                                        <td><code>{c.entity}</code></td>
                                        <td>{c.type}</td>
                                        <td><span className={`badge ${c.change === "added" ? "added" : c.change === "deleted" ? "deleted" : "modified"}`}>{c.change}</span></td>
                                        <td><code>{c.file}</code></td>
                                    </tr>
                                ))}
                            </tbody>
                        </table>
                    )}

                    <h2>Affected Components</h2>
                    {result.impact.affected.length === 0 ? (
                        <EmptyState title="No affected components" message="Nothing in the codebase depends on the changed entities." />
                    ) : (
                        <>
                            <div className="toolbar">
                                <div className="view-toggle">
                                    {["all", "direct", "indirect"].map((f) => (
                                        <button key={f} className={impactFilter === f ? "active" : ""} onClick={() => setImpactFilter(f)}>
                                            {f === "all" ? "All" : f === "direct" ? "Direct" : "Indirect"}
                                        </button>
                                    ))}
                                </div>
                                <span className="muted">{affected.length} shown</span>
                            </div>
                            <table className="table">
                                <thead><tr><th>Entity</th><th>Type</th><th>Level</th><th>Impact</th><th>Why affected</th></tr></thead>
                                <tbody>
                                    {affected.map((a) => (
                                        <tr key={a.entity}>
                                            <td><code>{a.entity}</code></td>
                                            <td>{a.type}</td>
                                            <td><span className="badge unchanged">L{a.level}</span></td>
                                            <td><span className={`badge ${LEVEL_STYLES[a.impact] || ""}`}>{a.impact}</span></td>
                                            <td>
                                                <ul className="reason-list">
                                                    {a.reasons.map((r, i) => <li key={i}>{r}</li>)}
                                                </ul>
                                            </td>
                                        </tr>
                                    ))}
                                </tbody>
                            </table>
                        </>
                    )}
                </>
            )}

            <p className="muted"><Link to={`/projects/${projectId}`}>← Back to overview</Link></p>
        </div>
    );
}
