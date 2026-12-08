import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { UploadCloud, FolderKanban, Server } from "lucide-react";
import Breadcrumb from "../components/Breadcrumb";
import PageHeader from "../components/PageHeader";
import Skeleton, { SkeletonTable } from "../components/Skeleton";
import EmptyState from "../components/EmptyState";
import api from "../api/api";
import { listProjects, getVersions, listAllAnalyses } from "../api/endpoints";

const SEVERITY_COLORS = { low: "#22c55e", medium: "#eab308", high: "#f97316", critical: "#ef4444" };
const CHANGE_COLORS = { added: "#22c55e", modified: "#eab308", deleted: "#ef4444", unchanged: "#8493a8" };
const SEVERITY_ORDER = ["low", "medium", "high", "critical"];

function DonutChart({ data, size = 140 }) {
    const total = data.reduce((s, d) => s + d.value, 0);
    const stroke = 14, r = (size - stroke) / 2, c = 2 * Math.PI * r;
    let offset = 0;

    return (
        <div className="donut-wrap">
            <svg width={size} height={size} viewBox={`0 0 ${size} ${size}`}>
                <circle cx={size / 2} cy={size / 2} r={r} fill="none" stroke="var(--panel-secondary)" strokeWidth={stroke} />
                {total > 0 && data.filter((d) => d.value > 0).map((d) => {
                    const frac = d.value / total;
                    const dash = `${frac * c} ${c}`;
                    const el = (
                        <circle
                            key={d.label}
                            cx={size / 2} cy={size / 2} r={r}
                            fill="none" stroke={d.color} strokeWidth={stroke}
                            strokeDasharray={dash}
                            strokeDashoffset={-offset * c}
                            transform={`rotate(-90 ${size / 2} ${size / 2})`}
                        />
                    );
                    offset += frac;
                    return el;
                })}
                <text x="50%" y="50%" textAnchor="middle" dominantBaseline="central"
                    fill="var(--text)" fontSize="20" fontWeight="600" fontFamily="var(--mono)">
                    {total}
                </text>
            </svg>
            <div className="donut-legend">
                {data.map((d) => (
                    <div key={d.label} className="donut-legend-row">
                        <span className="legend-dot" style={{ background: d.color }} />
                        <span className="legend-label">{d.label}</span>
                        <span className="legend-value">{d.value}</span>
                    </div>
                ))}
            </div>
        </div>
    );
}

export default function Dashboard() {
    const [status, setStatus] = useState("Checking...");
    const [projects, setProjects] = useState([]);
    const [stats, setStats] = useState({ versions: 0, files: 0, pythonFiles: 0 });
    const [analyses, setAnalyses] = useState([]);
    const [loading, setLoading] = useState(true);
    const [loadingAnalyses, setLoadingAnalyses] = useState(true);

    useEffect(() => {
        api.get("/health")
            .then((r) => setStatus(r.data.status))
            .catch(() => setStatus("Disconnected"));

        listProjects()
            .then(async (r) => {
                const projs = r.data.projects;
                setProjects(projs);

                // Aggregate version/file stats across projects.
                const results = await Promise.allSettled(
                    projs.map((p) => getVersions(p.project_id))
                );
                let versions = 0, files = 0, pyFiles = 0;
                results.forEach((res) => {
                    if (res.status === "fulfilled") {
                        res.value.data.versions.forEach((v) => {
                            versions += 1;
                            files += v.total_files || 0;
                            pyFiles += v.total_python_files || 0;
                        });
                    }
                });
                setStats({ versions, files, pythonFiles: pyFiles });
            })
            .catch(() => setProjects([]))
            .finally(() => setLoading(false));

        listAllAnalyses()
            .then((r) => setAnalyses(r.data.analyses || []))
            .catch(() => setAnalyses([]))
            .finally(() => setLoadingAnalyses(false));
    }, []);

    const changeData = [
        { label: "Added", value: analyses.reduce((s, a) => s + (a.files_added || 0), 0), color: CHANGE_COLORS.added },
        { label: "Modified", value: analyses.reduce((s, a) => s + (a.files_modified || 0), 0), color: CHANGE_COLORS.modified },
        { label: "Deleted", value: analyses.reduce((s, a) => s + (a.files_deleted || 0), 0), color: CHANGE_COLORS.deleted },
        { label: "Unchanged", value: analyses.reduce((s, a) => s + (a.files_unchanged || 0), 0), color: CHANGE_COLORS.unchanged },
    ];

    const severityData = SEVERITY_ORDER.map((lvl) => ({
        label: lvl[0].toUpperCase() + lvl.slice(1),
        value: analyses.filter((a) => (a.risk_level || "").toLowerCase() === lvl).length,
        color: SEVERITY_COLORS[lvl],
    }));
    const maxSeverity = Math.max(1, ...severityData.map((d) => d.value));
    const recentActivity = analyses.slice(0, 4);

    const maxVersions = Math.max(1, ...projects.map((p) => p.total_versions || 0));

    return (
        <div>
            <Breadcrumb items={[{ label: "Dashboard" }]} />
            <PageHeader
                title="Dashboard"
                subtitle="Overview of your projects and analysis activity"
                actions={
                    <Link className="btn primary" to="/upload">
                        <UploadCloud size={15} /> Upload New Project
                    </Link>
                }
            />

            <div className="cards">
                <div className="card">
                    <div className="card-label">Total Projects</div>
                    {loading ? <Skeleton width={60} height={26} style={{ marginTop: 8 }} /> : (
                        <div className="card-value">{projects.length}</div>
                    )}
                </div>
                <div className="card">
                    <div className="card-label">Total Versions</div>
                    {loading ? <Skeleton width={60} height={26} style={{ marginTop: 8 }} /> : (
                        <div className="card-value">{stats.versions}</div>
                    )}
                </div>
                <div className="card">
                    <div className="card-label">Files Analyzed</div>
                    {loading ? <Skeleton width={60} height={26} style={{ marginTop: 8 }} /> : (
                        <div className="card-value">{stats.files}</div>
                    )}
                </div>
                <div className="card">
                    <div className="card-label">Python Files</div>
                    {loading ? <Skeleton width={60} height={26} style={{ marginTop: 8 }} /> : (
                        <div className="card-value">{stats.pythonFiles}</div>
                    )}
                </div>
                <div className="card">
                    <div className="card-label">Backend Status</div>
                    <div className={`card-value ${status === "Healthy" ? "ok" : "bad"}`} style={{ fontSize: 18, marginTop: 10 }}>
                        <span style={{ display: "inline-flex", alignItems: "center", gap: 8 }}>
                            <Server size={16} /> {status}
                        </span>
                    </div>
                </div>
            </div>

            {projects.length > 0 && (
                <>
                    <h2>Versions per Project</h2>
                    <div className="card">
                        {projects.map((p) => (
                            <div key={p.project_id} style={{ marginBottom: 12 }}>
                                <div style={{ display: "flex", justifyContent: "space-between", fontSize: 12.5, marginBottom: 5 }}>
                                    <span style={{ color: "var(--text-muted)" }}>{p.project_name}</span>
                                    <span style={{ fontFamily: "var(--mono)", color: "var(--text)" }}>{p.total_versions}v</span>
                                </div>
                                <div className="progress-bar">
                                    <div
                                        className="progress-fill"
                                        style={{ width: `${((p.total_versions || 0) / maxVersions) * 100}%`, background: "var(--teal)" }}
                                    />
                                </div>
                            </div>
                        ))}
                    </div>
                </>
            )}

            <h2>Recent Projects</h2>
            {loading ? (
                <SkeletonTable rows={4} cols={4} />
            ) : projects.length === 0 ? (
                <EmptyState
                    icon={<FolderKanban size={36} />}
                    title="No projects yet"
                    message="Upload a project ZIP to start analyzing code changes and their impact."
                    action={<Link className="btn primary" to="/upload"><UploadCloud size={15} /> Upload Project</Link>}
                />
            ) : (
                <table className="table">
                    <thead>
                        <tr><th>Name</th><th>Versions</th><th>Uploaded</th><th></th></tr>
                    </thead>
                    <tbody>
                        {projects.slice(0, 5).map((p) => (
                            <tr key={p.project_id}>
                                <td>
                                    <span style={{ display: "inline-flex", alignItems: "center", gap: 8 }}>
                                        <FolderKanban size={14} color="#a7c7e7" />
                                        {p.project_name}
                                    </span>
                                </td>
                                <td><span style={{ fontFamily: "var(--mono)" }}>{p.total_versions}</span></td>
                                <td>{p.created_at ? new Date(p.created_at).toLocaleDateString() : "-"}</td>
                                <td><Link to={`/projects/${p.project_id}`}>Open</Link></td>
                            </tr>
                        ))}
                    </tbody>
                </table>
            )}

            <div className="dash-bottom">
                <div className="card dash-activity">
                    <div className="dash-card-head">
                        <span className="card-label">Recent Analysis Activity</span>
                        <Link to="/history" className="muted dash-more">View all</Link>
                    </div>
                    {loadingAnalyses ? (
                        <SkeletonTable rows={3} cols={4} />
                    ) : recentActivity.length === 0 ? (
                        <div className="muted" style={{ padding: "18px 0", textAlign: "center", fontSize: 13 }}>
                            No analysis activity yet — run an Impact Analysis on a project.
                        </div>
                    ) : (
                        recentActivity.map((a) => {
                            const changedFiles = (a.files_added || 0) + (a.files_modified || 0) + (a.files_deleted || 0);
                            return (
                                <Link key={a.id} to={`/reports/${a.project_id}/${a.id}`} className="feed-item">
                                    <span className="feed-dot" style={{ background: SEVERITY_COLORS[(a.risk_level || "").toLowerCase()] || "var(--text-dim)" }} />
                                    <div className="feed-body">
                                        <div className="feed-title">
                                            <strong>{a.project_name}</strong>
                                            <span className="muted">v{a.version_1_number} → v{a.version_2_number}</span>
                                        </div>
                                        <div className="feed-meta">
                                            <span>{a.created_at ? new Date(a.created_at).toLocaleString() : "-"}</span>
                                            <span>{changedFiles} file{changedFiles === 1 ? "" : "s"} changed</span>
                                            <span>{a.affected_total} affected</span>
                                        </div>
                                    </div>
                                    <span className={`badge risk-${(a.risk_level || "").toLowerCase()}`}>
                                        {a.risk_level || "unknown"}
                                    </span>
                                </Link>
                            );
                        })
                    )}
                </div>

                <div className="dash-side">
                    <div className="card">
                        <div className="card-label">Change Distribution</div>
                        <div className="card-sub">Files across all recorded analyses</div>
                        {loadingAnalyses ? (
                            <Skeleton width="100%" height={130} style={{ marginTop: 12 }} />
                        ) : changeData.every((d) => d.value === 0) ? (
                            <div className="muted" style={{ padding: "22px 0", textAlign: "center", fontSize: 13 }}>
                                No file change data yet.
                            </div>
                        ) : (
                            <DonutChart data={changeData} size={110} />
                        )}
                    </div>
                    <div className="card">
                        <div className="card-label">Impact Severity Overview</div>
                        <div className="card-sub">Analyses by risk level</div>
                        {loadingAnalyses ? (
                            <Skeleton width="100%" height={110} style={{ marginTop: 12 }} />
                        ) : analyses.length === 0 ? (
                            <div className="muted" style={{ padding: "22px 0", textAlign: "center", fontSize: 13 }}>
                                No analyses recorded yet.
                            </div>
                        ) : (
                            <div style={{ marginTop: 8 }}>
                                {severityData.map((d) => (
                                    <div key={d.label} className="sev-row">
                                        <div className="sev-label">
                                            <span className="legend-dot" style={{ background: d.color }} />
                                            {d.label}
                                            <span className="sev-count">{d.value}</span>
                                        </div>
                                        <div className="progress-bar slim">
                                            <div className="progress-fill" style={{ width: `${(d.value / maxSeverity) * 100}%`, background: d.color }} />
                                        </div>
                                    </div>
                                ))}
                            </div>
                        )}
                    </div>
                </div>
            </div>
        </div>
    );
}
