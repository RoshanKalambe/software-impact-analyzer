import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { History, FileText } from "lucide-react";
import Breadcrumb from "../components/Breadcrumb";
import PageHeader from "../components/PageHeader";
import SkeletonTable from "../components/Skeleton";
import EmptyState from "../components/EmptyState";
import { toast } from "../components/Toast";
import { listAllAnalyses } from "../api/endpoints";

const RISK_COLORS = { low: "#22c55e", medium: "#eab308", high: "#f97316", critical: "#ef4444" };

export default function AnalysisHistory() {
    const [analyses, setAnalyses] = useState([]);
    const [loading, setLoading] = useState(true);

    useEffect(() => {
        listAllAnalyses()
            .then((r) => setAnalyses(r.data.analyses))
            .catch(() => toast.error("Failed to load analysis history."))
            .finally(() => setLoading(false));
    }, []);

    return (
        <div>
            <Breadcrumb items={[{ label: "Analysis History" }]} />
            <PageHeader title="Analysis History" subtitle="Past impact analyses across all projects" />

            {loading ? (
                <SkeletonTable rows={5} cols={7} />
            ) : analyses.length === 0 ? (
                <EmptyState
                    icon={<History size={36} />}
                    title="No analyses yet"
                    message="Run an Impact Analysis on a project to see results here."
                    action={<Link className="btn primary" to="/projects">Go to Projects</Link>}
                />
            ) : (
                <table className="table">
                    <thead>
                        <tr>
                            <th>Project</th><th>Versions</th><th>Date</th>
                            <th>Changed</th><th>Affected</th><th>Risk</th><th></th>
                        </tr>
                    </thead>
                    <tbody>
                        {analyses.map((a) => (
                            <tr key={a.id}>
                                <td>
                                    <Link to={`/projects/${a.project_id}`} style={{ color: "var(--text)", fontWeight: 500 }}>
                                        {a.project_name}
                                    </Link>
                                </td>
                                <td><span style={{ fontFamily: "var(--mono)" }}>v{a.version_1_number} → v{a.version_2_number}</span></td>
                                <td>{a.created_at ? new Date(a.created_at).toLocaleString() : "-"}</td>
                                <td>{a.changed_entities}</td>
                                <td>{a.affected_total}</td>
                                <td>
                                    <span className={`badge risk-${(a.risk_level || "").toLowerCase()}`}>
                                        {a.risk_level} · {a.risk_score}
                                    </span>
                                </td>
                                <td>
                                    <Link className="btn ghost" style={{ padding: "4px 10px", fontSize: 12.5 }}
                                        to={`/reports/${a.project_id}/${a.id}`}>
                                        <FileText size={13} /> Report
                                    </Link>
                                </td>
                            </tr>
                        ))}
                    </tbody>
                </table>
            )}
        </div>
    );
}
