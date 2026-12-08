import { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { GitCompareArrows, Radar, Waypoints, UploadCloud, FileArchive, X, CircleCheck } from "lucide-react";
import Breadcrumb from "../components/Breadcrumb";
import PageHeader from "../components/PageHeader";
import ProjectNav from "../components/ProjectNav";
import SkeletonTable from "../components/Skeleton";
import EmptyState from "../components/EmptyState";
import { toast } from "../components/Toast";
import { getVersions, uploadVersion } from "../api/endpoints";

const MAX_SIZE = 50 * 1024 * 1024;

function formatSize(bytes) {
    if (bytes < 1024) return `${bytes} B`;
    if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
    return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
}

export default function ProjectDetails() {
    const { projectId } = useParams();
    const [data, setData] = useState(null);
    const [file, setFile] = useState(null);
    const [loading, setLoading] = useState(true);
    const [uploading, setUploading] = useState(false);
    const [progress, setProgress] = useState(0);
    const [error, setError] = useState("");

    const load = () => {
        getVersions(projectId)
            .then((r) => setData(r.data))
            .catch(() => {
                setError("Failed to load project.");
                toast.error("Failed to load project.");
            })
            .finally(() => setLoading(false));
    };

    useEffect(load, [projectId]);

    const pickFile = (f) => {
        if (!f) return;
        if (!f.name.toLowerCase().endsWith(".zip")) return toast.error("Only ZIP files are supported.");
        if (f.size > MAX_SIZE) return toast.error(`File exceeds the 50 MB limit.`);
        setFile(f);
    };

    const submitVersion = async (e) => {
        e.preventDefault();
        if (!file) return setError("Choose a ZIP file.");
        setUploading(true);
        setError("");
        setProgress(0);
        try {
            const r = await uploadVersion(projectId, file, setProgress);
            toast.success(`Version ${r.data.version_number} uploaded.`);
            setFile(null);
            load();
        } catch (err) {
            const msg = err.response?.data?.detail || "Upload failed.";
            setError(msg);
            toast.error(msg);
        } finally {
            setUploading(false);
        }
    };

    if (loading) return (
        <div>
            <SkeletonTable rows={6} cols={5} />
        </div>
    );
    if (error && !data) return <p className="error">{error}</p>;
    if (!data) return null;

    const versions = data.versions || [];
    const latestId = versions.length ? versions[versions.length - 1].version_id : null;

    return (
        <div>
            <Breadcrumb items={[{ label: "Projects", to: "/projects" }, { label: data.project_name }]} />
            <PageHeader
                title={data.project_name}
                subtitle={`Project #${projectId} — ${data.total_versions} version(s)`}
            />
            <ProjectNav projectId={projectId} projectName={data.project_name} />

            <div className="actions">
                <Link className="btn" to={`/projects/${projectId}/compare`}><GitCompareArrows size={15} /> Compare Versions</Link>
                <Link className="btn" to={`/projects/${projectId}/impact`}><Radar size={15} /> Impact Analysis</Link>
                <Link className="btn" to={`/projects/${projectId}/graph`}><Waypoints size={15} /> Dependency Graph</Link>
            </div>

            <h2>Version History</h2>
            {versions.length === 0 ? (
                <EmptyState
                    icon={<UploadCloud size={36} />}
                    title="No versions yet"
                    message="Upload a ZIP archive below to create Version 1."
                />
            ) : (
                <div className="timeline">
                    {[...versions].reverse().map((v) => {
                        const isLatest = v.version_id === latestId;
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
                                    <Link className="btn ghost" style={{ padding: "5px 10px", fontSize: 12.5 }}
                                        to={`/projects/${projectId}/compare?v2=${v.version_id}`}>
                                        Compare →
                                    </Link>
                                </div>
                            </div>
                        );
                    })}
                </div>
            )}

            <h2>Upload New Version</h2>
            <form className="card form inline" onSubmit={submitVersion}>
                <label
                    className="dropzone"
                    style={{ flex: 1, minWidth: 260, padding: "18px 20px", display: file ? "flex" : "block", alignItems: "center", gap: 12, textAlign: "left", cursor: uploading ? "default" : "pointer" }}
                    onDragOver={(e) => e.preventDefault()}
                    onDrop={(e) => { e.preventDefault(); if (!uploading) pickFile(e.dataTransfer.files?.[0]); }}
                >
                    <input
                        type="file"
                        accept=".zip"
                        style={{ display: "none" }}
                        disabled={uploading}
                        onChange={(e) => pickFile(e.target.files?.[0])}
                    />
                    {file ? (
                        <>
                            <FileArchive size={22} color="#a7c7e7" />
                            <div style={{ flex: 1, minWidth: 0 }}>
                                <div className="file-chip-name">{file.name}</div>
                                <div className="file-chip-size">{formatSize(file.size)}</div>
                            </div>
                            <button
                                type="button"
                                className="btn ghost"
                                style={{ padding: "4px 8px" }}
                                onClick={(e) => { e.preventDefault(); e.stopPropagation(); setFile(null); }}
                            >
                                <X size={14} />
                            </button>
                        </>
                    ) : (
                        <>
                            <UploadCloud size={20} className="dropzone-icon" style={{ display: "inline-block", verticalAlign: -4, marginRight: 8 }} />
                            <span className="dropzone-title" style={{ fontSize: 13.5 }}>Drop a new version ZIP here or click to browse</span>
                            <div className="dropzone-hint" style={{ marginTop: 4 }}>Max 50 MB · becomes v{data.total_versions + 1}</div>
                        </>
                    )}
                </label>
                <button className="btn primary" disabled={uploading || !file}>
                    <UploadCloud size={15} /> {uploading ? "Uploading..." : "Upload Version"}
                </button>
            </form>
            {uploading && (
                <div style={{ maxWidth: 480, marginTop: 10 }}>
                    <div className="progress-bar"><div className="progress-fill" style={{ width: `${progress}%` }} /></div>
                    <div className="muted" style={{ fontSize: 12, marginTop: 4 }}>{progress}% uploaded</div>
                </div>
            )}
            {error && <p className="error">{error}</p>}
        </div>
    );
}
