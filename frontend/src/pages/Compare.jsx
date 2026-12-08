import { useEffect, useMemo, useState } from "react";
import { useParams, useSearchParams, Link } from "react-router-dom";
import { Search } from "lucide-react";
import VersionSelect from "../components/VersionSelect";
import Breadcrumb from "../components/Breadcrumb";
import ProjectNav from "../components/ProjectNav";
import DiffViewer from "../components/DiffViewer";
import { GitCompareArrows, FileDiff } from "lucide-react";
import { getVersions, compareVersions, compareVersionsAst } from "../api/endpoints";

const CHANGE_STYLES = {
    added: "added", deleted: "deleted", modified: "modified",
    unchanged: "unchanged", error: "deleted",
};

function EntityDiff({ title, diff }) {
    if (!diff) return null;
    return (
        <div className="diff-block">
            <h4>{title}</h4>
            {["added", "deleted", "modified", "unchanged"].map((k) =>
                diff[k]?.length ? (
                    <div key={k} className="diff-row">
                        <span className={`badge ${CHANGE_STYLES[k]}`}>{k}</span>
                        <code>{diff[k].join(", ")}</code>
                    </div>
                ) : null
            )}
        </div>
    );
}

function FileCard({ path, fd, onViewDiff }) {
    const [open, setOpen] = useState(fd.status !== "unchanged");
    return (
        <div className="card file-card">
            <div className="file-head" onClick={() => setOpen(!open)}>
                <span className={`badge ${CHANGE_STYLES[fd.status] || ""}`}>{fd.status}</span>
                <code>{path}</code>
                {fd.module_level_changed && <span className="badge modified">module-level</span>}
                <span style={{ flex: 1 }} />
                {onViewDiff && (
                    <button
                        className="btn ghost"
                        style={{ padding: "4px 10px", fontSize: 12 }}
                        onClick={(e) => { e.stopPropagation(); onViewDiff(path); }}
                    >
                        <FileDiff size={13} /> View Diff
                    </button>
                )}
            </div>
            {open && (
                <div className="file-body">
                    {fd.error && <p className="error">{fd.error}</p>}
                    <EntityDiff title="Functions" diff={fd.functions} />
                    <EntityDiff title="Methods" diff={fd.methods} />
                    {fd.classes && (
                        <div className="diff-block">
                            <h4>Classes</h4>
                            {fd.classes.added?.length > 0 && (
                                <div className="diff-row"><span className="badge added">added</span><code>{fd.classes.added.join(", ")}</code></div>
                            )}
                            {fd.classes.deleted?.length > 0 && (
                                <div className="diff-row"><span className="badge deleted">deleted</span><code>{fd.classes.deleted.join(", ")}</code></div>
                            )}
                            {fd.classes.unchanged?.length > 0 && (
                                <div className="diff-row"><span className="badge unchanged">unchanged</span><code>{fd.classes.unchanged.join(", ")}</code></div>
                            )}
                            {(fd.classes.modified || []).map((c) => (
                                <div key={c.class} className="diff-row">
                                    <span className="badge modified">modified</span>
                                    <code>{c.class}</code>
                                    <ul className="detail-list">
                                        {Object.entries(c)
                                            .filter(([k, v]) => k !== "class" && Array.isArray(v) && v.length)
                                            .map(([k, v]) => (
                                                <li key={k}><strong>{k}:</strong> {v.join(", ")}</li>
                                            ))}
                                    </ul>
                                </div>
                            ))}
                        </div>
                    )}
                </div>
            )}
        </div>
    );
}

export default function Compare() {
    const { projectId } = useParams();
    const [params, setParams] = useSearchParams();
    const [versions, setVersions] = useState([]);
    const [projectName, setProjectName] = useState("");
    const [v1, setV1] = useState(params.get("v1") ? Number(params.get("v1")) : null);
    const [v2, setV2] = useState(params.get("v2") ? Number(params.get("v2")) : null);
    const [fileResult, setFileResult] = useState(null);
    const [astResult, setAstResult] = useState(null);
    const [loading, setLoading] = useState(false);
    const [error, setError] = useState("");
    const [statusFilter, setStatusFilter] = useState("all");
    const [query, setQuery] = useState("");
    const [includeUnchanged, setIncludeUnchanged] = useState(false);
    const [diffTarget, setDiffTarget] = useState(null);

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
        setFileResult(null);
        setAstResult(null);
        setParams({ v1: String(v1), v2: String(v2) });
        try {
            const [fc, ac] = await Promise.all([
                compareVersions(projectId, v1, v2),
                compareVersionsAst(projectId, v1, v2, includeUnchanged),
            ]);
            setFileResult(fc.data.comparison);
            setAstResult(ac.data.comparison);
        } catch (err) {
            setError(err.response?.data?.detail || "Comparison failed.");
        } finally {
            setLoading(false);
        }
    };

    const q = query.trim().toLowerCase();
    const statusOf = (f) =>
        fileResult?.added_files.includes(f) ? "added"
        : fileResult?.deleted_files.includes(f) ? "deleted" : "modified";

    const changedFiles = useMemo(() => {
        if (!fileResult) return [];
        return [...fileResult.added_files, ...fileResult.deleted_files, ...fileResult.modified_files]
            .map((f) => ({ path: f, status: statusOf(f) }))
            .filter((x) => (statusFilter === "all" || x.status === statusFilter) && (!q || x.path.toLowerCase().includes(q)))
            .sort((a, b) => a.path.localeCompare(b.path));
    // eslint-disable-next-line react-hooks/exhaustive-deps
    }, [fileResult, statusFilter, query]);

    const astFiles = useMemo(() => {
        if (!astResult) return [];
        return Object.entries(astResult.files)
            .filter(([path, fd]) =>
                (statusFilter === "all" || fd.status === statusFilter) &&
                (!q || path.toLowerCase().includes(q))
            )
            .sort(([a], [b]) => a.localeCompare(b));
    // eslint-disable-next-line react-hooks/exhaustive-deps
    }, [astResult, statusFilter, query]);

    return (
        <div>
            <Breadcrumb items={[{ label: "Projects", to: "/projects" }, { label: projectName || `Project #${projectId}`, to: `/projects/${projectId}` }, { label: "Compare" }]} />
            <ProjectNav projectId={projectId} projectName={projectName} />
            <h1>Version Comparison</h1>
            <div className="card form inline">
                <VersionSelect versions={versions} value={v1} onChange={setV1} label="Version 1 (old)" />
                <VersionSelect versions={versions} value={v2} onChange={setV2} label="Version 2 (new)" />
                <label className="field" style={{ flexDirection: "row", alignItems: "center", gap: 8 }}>
                    <input
                        type="checkbox"
                        checked={includeUnchanged}
                        onChange={(e) => setIncludeUnchanged(e.target.checked)}
                        style={{ minWidth: "auto" }}
                    />
                    <span style={{ fontSize: 13 }}>Include unchanged files</span>
                </label>
                <button className="btn primary" onClick={run} disabled={loading}>
                    <GitCompareArrows size={15} /> {loading ? "Comparing..." : "Compare"}
                </button>
            </div>
            {error && <p className="error">{error}</p>}
            {loading && <p className="muted">Comparing versions...</p>}

            {(fileResult || astResult) && !loading && (
                <div className="toolbar">
                    <div style={{ position: "relative", flex: 1, minWidth: 200, maxWidth: 340 }}>
                        <Search size={14} style={{ position: "absolute", left: 11, top: "50%", transform: "translateY(-50%)", color: "var(--text-dim)" }} />
                        <input
                            type="search"
                            placeholder="Filter files..."
                            value={query}
                            onChange={(e) => setQuery(e.target.value)}
                            style={{ width: "100%", paddingLeft: 32 }}
                        />
                    </div>
                    <div className="view-toggle">
                        {["all", "added", "deleted", "modified", "unchanged"].map((s) => (
                            <button key={s} className={statusFilter === s ? "active" : ""} onClick={() => setStatusFilter(s)}>
                                {s}
                            </button>
                        ))}
                    </div>
                </div>
            )}

            {fileResult && (
                <>
                    <h2>File-Level Changes (SHA-256)</h2>
                    <div className="cards">
                        {Object.entries(fileResult.summary)
                            .filter(([k]) => k !== "total_files_version_1" && k !== "total_files_version_2")
                            .map(([k, v]) => (
                                <div className="card" key={k}>
                                    <div className="card-label">{k}</div>
                                    <div className="card-value">{v}</div>
                                </div>
                            ))}
                    </div>
                    <h3>Changed Files {changedFiles.length > 0 && <span className="muted" style={{ fontWeight: 400 }}>({changedFiles.length})</span>}</h3>
                    {changedFiles.length === 0 && <p className="muted">No files match the current filter.</p>}
                    {changedFiles.map((f) => (
                        <div
                            key={f.path}
                            className="diff-row"
                            style={{ cursor: "pointer" }}
                            onClick={() => setDiffTarget(f.path)}
                            title="Click to view line diff"
                        >
                            <span className={`badge ${CHANGE_STYLES[f.status]}`}>{f.status}</span>
                            <code>{f.path}</code>
                            <FileDiff size={13} color="#b8c5d6" />
                        </div>
                    ))}
                </>
            )}

            {astResult && (
                <>
                    <h2>AST-Level Changes</h2>
                    <div className="cards">
                        {Object.entries(astResult.summary)
                            .filter(([k]) => k.startsWith("python_files") || k.startsWith("functions") || k.startsWith("methods") || k.startsWith("classes"))
                            .map(([k, v]) => (
                                <div className="card" key={k}>
                                    <div className="card-label">{k.replace(/_/g, " ")}</div>
                                    <div className="card-value">{v}</div>
                                </div>
                            ))}
                    </div>
                    {astResult.non_python_files && Object.values(astResult.non_python_files).some((l) => l.length) && (
                        <p className="muted">
                            Non-Python changes:{" "}
                            {[...astResult.non_python_files.added, ...astResult.non_python_files.deleted, ...astResult.non_python_files.modified].join(", ")}
                        </p>
                    )}
                    <h3>Python Files {astFiles.length > 0 && <span className="muted" style={{ fontWeight: 400 }}>({astFiles.length})</span>}</h3>
                    {astFiles.length === 0 && <p className="muted">No files match the current filter.</p>}
                    {astFiles.map(([path, fd]) => (
                        <FileCard key={path} path={path} fd={fd} onViewDiff={fd.status !== "error" ? setDiffTarget : null} />
                    ))}
                </>
            )}

            <p className="muted"><Link to={`/projects/${projectId}`}>← Back to overview</Link></p>

            {diffTarget && (
                <DiffViewer
                    projectId={projectId}
                    version1Id={v1}
                    version2Id={v2}
                    filePath={diffTarget}
                    onClose={() => setDiffTarget(null)}
                />
            )}
        </div>
    );
}
