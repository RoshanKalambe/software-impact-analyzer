import { useRef, useState } from "react";
import { Link } from "react-router-dom";
import { UploadCloud, FileArchive, X, FolderCheck, AlertCircle, SearchCheck, GitBranch, ArrowLeftRight } from "lucide-react";
import Breadcrumb from "../components/Breadcrumb";
import PageHeader from "../components/PageHeader";
import { toast } from "../components/Toast";
import { uploadProject } from "../api/endpoints";

const MAX_SIZE = 50 * 1024 * 1024; // matches backend MAX_ZIP_SIZE

function formatSize(bytes) {
    if (bytes < 1024) return `${bytes} B`;
    if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
    return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
}

function FileDropzone({ file, onFile, disabled }) {
    const inputRef = useRef(null);
    const [dragOver, setDragOver] = useState(false);

    const pick = (f) => {
        if (!f) return;
        if (!f.name.toLowerCase().endsWith(".zip")) {
            toast.error("Only ZIP files are supported.");
            return;
        }
        if (f.size > MAX_SIZE) {
            toast.error(`File exceeds the 50 MB limit (${formatSize(f.size)}).`);
            return;
        }
        onFile(f);
    };

    return (
        <div>
            <div
                className={`dropzone ${dragOver ? "dragover" : ""}`}
                onClick={() => !disabled && inputRef.current?.click()}
                onDragOver={(e) => { e.preventDefault(); setDragOver(true); }}
                onDragLeave={() => setDragOver(false)}
                onDrop={(e) => {
                    e.preventDefault();
                    setDragOver(false);
                    if (!disabled) pick(e.dataTransfer.files?.[0]);
                }}
            >
                <UploadCloud size={36} className="dropzone-icon" />
                <div className="dropzone-title">Drag &amp; drop your ZIP file here</div>
                <div className="dropzone-hint">or</div>
                <span className="dropzone-browse">Browse Files</span>
                <div className="dropzone-hint" style={{ marginTop: 12 }}>
                    ZIP archive · Max {formatSize(MAX_SIZE)}
                </div>
                <input
                    ref={inputRef}
                    type="file"
                    accept=".zip"
                    style={{ display: "none" }}
                    onChange={(e) => pick(e.target.files?.[0])}
                />
            </div>

            {file && (
                <div className="file-chip" style={{ marginTop: 12 }}>
                    <FileArchive size={20} color="#a7c7e7" />
                    <div className="file-chip-info">
                        <div className="file-chip-name">{file.name}</div>
                        <div className="file-chip-size">{formatSize(file.size)}</div>
                    </div>
                    <button
                        className="btn ghost"
                        style={{ padding: "5px 9px" }}
                        onClick={(e) => { e.stopPropagation(); onFile(null); }}
                        title="Remove file"
                    >
                        <X size={15} />
                    </button>
                </div>
            )}
        </div>
    );
}

export default function UploadProject() {
    const [name, setName] = useState("");
    const [file, setFile] = useState(null);
    const [loading, setLoading] = useState(false);
    const [progress, setProgress] = useState(0);
    const [result, setResult] = useState(null);
    const [error, setError] = useState("");

    const submit = async (e) => {
        e.preventDefault();
        setError("");
        setResult(null);

        if (!name.trim()) return setError("Project name is required.");
        if (!file) return setError("Please choose a ZIP file.");

        setLoading(true);
        setProgress(0);
        try {
            const r = await uploadProject(name.trim(), file, setProgress);
            setResult(r.data);
            toast.success(`Project "${r.data.project_name}" uploaded as Version 1.`);
        } catch (err) {
            const msg = err.response?.data?.detail || "Upload failed.";
            setError(msg);
            toast.error(msg);
        } finally {
            setLoading(false);
        }
    };

    const steps = [
        { icon: <UploadCloud size={14} />, title: "Upload Project ZIP", sub: "Your archive is received and stored as Version 1." },
        { icon: <SearchCheck size={14} />, title: "Extract & Analyze Files", sub: "Python files are parsed into an AST structure." },
        { icon: <GitBranch size={14} />, title: "Create Version 1", sub: "The project snapshot is registered in your workspace." },
        { icon: <ArrowLeftRight size={14} />, title: "Start Comparing Versions", sub: "Upload more versions to analyze code changes and impact." },
    ];

    return (
        <div>
            <Breadcrumb items={[{ label: "Projects", to: "/projects" }, { label: "Upload" }]} />
            <PageHeader
                title="Upload Project"
                subtitle="Upload a ZIP archive of your project. It becomes Version 1."
            />

            <div className="upload-layout">
                <form className="card form" onSubmit={submit} style={{ maxWidth: "none" }}>
                <label className="field">
                    <span>Project Name *</span>
                    <input
                        type="text"
                        value={name}
                        onChange={(e) => setName(e.target.value)}
                        placeholder="e.g. Payment Service"
                    />
                </label>

                <div className="field">
                    <span>Project ZIP *</span>
                    <FileDropzone file={file} onFile={setFile} disabled={loading} />
                </div>

                {loading && (
                    <div>
                        <div style={{ display: "flex", justifyContent: "space-between", fontSize: 12.5, color: "var(--text-muted)", marginBottom: 6 }}>
                            <span>Uploading... {progress}%</span>
                            <span>{file ? formatSize(file.size) : ""}</span>
                        </div>
                        <div className="progress-bar">
                            <div className="progress-fill" style={{ width: `${progress}%` }} />
                        </div>
                    </div>
                )}

                {error && (
                    <p className="error" style={{ display: "flex", alignItems: "center", gap: 6 }}>
                        <AlertCircle size={14} /> {error}
                    </p>
                )}

                <button className="btn primary" disabled={loading} style={{ alignSelf: "flex-start", padding: "11px 24px" }}>
                    <UploadCloud size={16} /> {loading ? "Uploading..." : "Upload Project"}
                </button>
                </form>

                <div className="upload-side">
                    <div className="card">
                        <div className="card-label">Upload Guidelines</div>
                        <div className="info-rows" style={{ marginTop: 8 }}>
                            <div className="info-row">
                                <span className="info-label">Supported format</span>
                                <span className="info-value">.zip</span>
                            </div>
                            <div className="info-row">
                                <span className="info-label">Max ZIP size</span>
                                <span className="info-value">50 MB</span>
                            </div>
                            <div className="info-row">
                                <span className="info-label">Max extracted size</span>
                                <span className="info-value">200 MB</span>
                            </div>
                            <div className="info-row">
                                <span className="info-label">Max files</span>
                                <span className="info-value">5,000</span>
                            </div>
                        </div>
                    </div>

                    <div className="card">
                        <div className="card-label">What Happens Next?</div>
                        <div className="steps" style={{ marginTop: 10 }}>
                            {steps.map((s, i) => (
                                <div className="step" key={s.title}>
                                    <span className="step-num">{i + 1}</span>
                                    <div className="step-text">
                                        <span style={{ display: "inline-flex", alignItems: "center", gap: 6, color: "var(--accent)" }}>
                                            {s.icon} {s.title}
                                        </span>
                                        <span className="step-sub">{s.sub}</span>
                                    </div>
                                </div>
                            ))}
                        </div>
                    </div>
                </div>
            </div>

            {result && (
                <div className="card success" style={{ marginTop: 20 }}>
                    <h3 style={{ display: "flex", alignItems: "center", gap: 8 }}>
                        <FolderCheck size={16} color="#22c55e" /> Uploaded successfully
                    </h3>
                    <p>{result.project_name} — Version {result.version_number}</p>
                    <p className="muted">
                        {result.total_files} files ({result.total_python_files} Python)
                    </p>
                    <Link className="btn" to={`/projects/${result.project_id}`}>
                        <FolderCheck size={15} /> Open Project
                    </Link>
                </div>
            )}
        </div>
    );
}
