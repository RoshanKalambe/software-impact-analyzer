import { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { CircleCheck, GitCompareArrows } from "lucide-react";
import Breadcrumb from "../components/Breadcrumb";
import ProjectNav from "../components/ProjectNav";
import SkeletonTable from "../components/Skeleton";
import { toast } from "../components/Toast";
import { getVersions } from "../api/endpoints";

export default function VersionHistory() {
    const { projectId } = useParams();
    const [data, setData] = useState(null);
    const [loading, setLoading] = useState(true);

    useEffect(() => {
        getVersions(projectId)
            .then((r) => setData(r.data))
            .catch(() => toast.error("Failed to load versions."))
            .finally(() => setLoading(false));
    }, [projectId]);

    if (loading) return <SkeletonTable rows={6} cols={5} />;
    if (!data) return null;

    const versions = data.versions || [];
    const sorted = [...versions].sort((a, b) => a.version_number - b.version_number);
    const latestId = sorted.length ? sorted[sorted.length - 1].version_id : null;

    return (
        <div>
            <Breadcrumb items={[
                { label: "Projects", to: "/projects" },
                { label: data.project_name || `Project #${projectId}`, to: `/projects/${projectId}` },
                { label: "Version History" },
            ]} />
            <ProjectNav projectId={projectId} projectName={data.project_name} />
            <h1>Version History</h1>
            <p className="muted">{sorted.length} version(s) — project evolution from v1 to latest</p>

            {sorted.length === 0 ? (
                <p className="muted">No versions uploaded yet.</p>
            ) : (
                <>
                    <div className="timeline" style={{ marginBottom: 28 }}>
                        {[...sorted].reverse().map((v, idx) => {
                            const isLatest = v.version_id === latestId;
                            const prev = sorted[sorted.length - 2 - idx]; // version uploaded before this one
                            return (
                                <div key={v.version_id} className={`timeline-item ${isLatest ? "latest" : ""}`}>
                                    <div className="timeline-dot">
                                        {isLatest && <CircleCheck size={10} color="#22c55e" />}
                                    </div>
                                    <div className="timeline-card">
                                        <span className="timeline-version">v{v.version_number}</span>
                                        {isLatest && <span className="badge added">latest</span>}
                                        <div className="timeline-meta">
                                            <span>{v.original_filename}</span>
                                            <span>{v.total_files} files · {v.total_python_files} Python</span>
                                            <span>{v.created_at ? new Date(v.created_at).toLocaleString() : "-"}</span>
                                        </div>
                                        <span style={{ flex: 1 }} />
                                        {prev && (
                                            <Link
                                                className="btn ghost"
                                                style={{ padding: "5px 10px", fontSize: 12.5 }}
                                                to={`/projects/${projectId}/compare?v1=${prev.version_id}&v2=${v.version_id}`}
                                            >
                                                <GitCompareArrows size={13} /> Compare v{prev.version_number} → v{v.version_number}
                                            </Link>
                                        )}
                                    </div>
                                </div>
                            );
                        })}
                    </div>

                    <h2>All Versions</h2>
                    <table className="table">
                        <thead>
                            <tr><th>Version</th><th>File</th><th>Files</th><th>Python</th><th>Uploaded</th><th></th></tr>
                        </thead>
                        <tbody>
                            {sorted.map((v) => (
                                <tr key={v.version_id}>
                                    <td><span style={{ fontFamily: "var(--mono)", fontWeight: 600 }}>v{v.version_number}</span></td>
                                    <td><code>{v.original_filename}</code></td>
                                    <td>{v.total_files}</td>
                                    <td>{v.total_python_files}</td>
                                    <td>{v.created_at ? new Date(v.created_at).toLocaleString() : "-"}</td>
                                    <td>
                                        <Link to={`/projects/${projectId}/graph`}>Graph</Link>
                                    </td>
                                </tr>
                            ))}
                        </tbody>
                    </table>
                </>
            )}
        </div>
    );
}
