import { useEffect, useMemo, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import {
    FolderKanban, Search, ArrowUpDown, LayoutGrid, Table2,
    UploadCloud, FolderOpen, MoreVertical,
} from "lucide-react";
import Breadcrumb from "../components/Breadcrumb";
import PageHeader from "../components/PageHeader";
import EmptyState from "../components/EmptyState";
import SkeletonTable from "../components/Skeleton";
import { toast } from "../components/Toast";
import { listProjects, getVersions } from "../api/endpoints";

const SORTS = {
    newest: (a, b) => new Date(b.created_at || 0) - new Date(a.created_at || 0),
    name: (a, b) => a.project_name.localeCompare(b.project_name),
    versions: (a, b) => (b.total_versions || 0) - (a.total_versions || 0),
};

export default function Projects() {
    const navigate = useNavigate();
    const [projects, setProjects] = useState([]);
    const [loading, setLoading] = useState(true);
    const [error, setError] = useState("");
    const [query, setQuery] = useState("");
    const [sort, setSort] = useState("newest");
    const [view, setView] = useState("table");
    const [menuFor, setMenuFor] = useState(null);
    const [versionInfo, setVersionInfo] = useState({}); // pid -> { files, totalFiles, lastUpload }

    useEffect(() => {
        listProjects()
            .then(async (r) => {
                const projs = r.data.projects;
                setProjects(projs);
                const results = await Promise.allSettled(projs.map((p) => getVersions(p.project_id)));
                const info = {};
                results.forEach((res, i) => {
                    if (res.status !== "fulfilled") return;
                    const versions = res.value.data.versions || [];
                    const latest = versions.reduce((a, b) => ((b.version_number || 0) > (a?.version_number || 0) ? b : a), null);
                    const lastUpload = versions.reduce((m, v) => {
                        const t = v.created_at ? new Date(v.created_at).getTime() : 0;
                        return t > m ? t : m;
                    }, 0);
                    info[projs[i].project_id] = {
                        files: latest?.total_files ?? null,
                        totalFiles: versions.reduce((s, v) => s + (v.total_files || 0), 0),
                        lastUpload: lastUpload ? new Date(lastUpload).toISOString() : null,
                    };
                });
                setVersionInfo(info);
            })
            .catch(() => {
                setError("Failed to load projects.");
                toast.error("Failed to load projects.");
            })
            .finally(() => setLoading(false));
    }, []);

    const filtered = useMemo(() => {
        const q = query.trim().toLowerCase();
        const list = projects.filter(
            (p) => !q || p.project_name.toLowerCase().includes(q) || (p.original_filename || "").toLowerCase().includes(q)
        );
        return [...list].sort(SORTS[sort]);
    }, [projects, query, sort]);

    const totalVersions = projects.reduce((s, p) => s + (p.total_versions || 0), 0);
    const totalFiles = projects.reduce((s, p) => s + (versionInfo[p.project_id]?.totalFiles || 0), 0);

    const fmtDate = (d) => (d ? new Date(d).toLocaleDateString() : "-");

    return (
        <div>
            <Breadcrumb items={[{ label: "Projects" }]} />
            <PageHeader
                title="Projects"
                subtitle={`${projects.length} project${projects.length === 1 ? "" : "s"}`}
                actions={
                    <Link className="btn primary" to="/upload">
                        <UploadCloud size={15} /> Upload Project
                    </Link>
                }
            />

            {!loading && projects.length > 0 && (
                <div className="cards" style={{ marginTop: 0 }}>
                    <div className="card">
                        <div className="card-label">Total Projects</div>
                        <div className="card-value">{projects.length}</div>
                    </div>
                    <div className="card">
                        <div className="card-label">Total Versions</div>
                        <div className="card-value">{totalVersions}</div>
                    </div>
                    <div className="card">
                        <div className="card-label">Files Analyzed</div>
                        <div className="card-value">{totalFiles || "-"}</div>
                    </div>
                </div>
            )}

            <div className="toolbar">
                <div style={{ position: "relative", flex: 1, minWidth: 200, maxWidth: 380 }}>
                    <Search size={14} style={{ position: "absolute", left: 11, top: "50%", transform: "translateY(-50%)", color: "var(--text-dim)" }} />
                    <input
                        type="search"
                        placeholder="Search projects..."
                        value={query}
                        onChange={(e) => setQuery(e.target.value)}
                        style={{ width: "100%", paddingLeft: 32 }}
                    />
                </div>
                <select value={sort} onChange={(e) => setSort(e.target.value)} style={{ width: "auto" }}>
                    <option value="newest">Newest first</option>
                    <option value="name">Name A–Z</option>
                    <option value="versions">Most versions</option>
                </select>
                <div className="view-toggle">
                    <button className={view === "table" ? "active" : ""} onClick={() => setView("table")} title="Table view">
                        <Table2 size={15} />
                    </button>
                    <button className={view === "cards" ? "active" : ""} onClick={() => setView("cards")} title="Card view">
                        <LayoutGrid size={15} />
                    </button>
                </div>
            </div>

            {error && <p className="error">{error}</p>}
            {loading && <SkeletonTable rows={4} cols={5} />}

            {!loading && filtered.length === 0 && (
                <EmptyState
                    icon={query ? <Search size={36} /> : <FolderKanban size={36} />}
                    title={query ? "No matching projects" : "No projects yet"}
                    message={query ? `Nothing matches "${query}".` : "Upload a project ZIP to start analyzing code changes."}
                    action={!query && <Link className="btn primary" to="/upload"><UploadCloud size={15} /> Upload Project</Link>}
                />
            )}

            {!loading && filtered.length > 0 && view === "table" && (
                <table className="table">
                    <thead>
                        <tr>
                            <th>Name</th><th>File</th><th>Versions</th><th>Files</th><th>Created</th><th>Last Upload</th><th></th>
                        </tr>
                    </thead>
                    <tbody>
                        {filtered.map((p) => (
                            <tr key={p.project_id}>
                                <td>
                                    <Link to={`/projects/${p.project_id}`} style={{ color: "var(--text)", fontWeight: 500 }}>
                                        {p.project_name}
                                    </Link>
                                </td>
                                <td><code>{p.original_filename}</code></td>
                                <td><span style={{ fontFamily: "var(--mono)" }}>{p.total_versions}</span></td>
                                <td><span style={{ fontFamily: "var(--mono)" }}>{versionInfo[p.project_id]?.files ?? "-"}</span></td>
                                <td>{fmtDate(p.created_at)}</td>
                                <td>{fmtDate(versionInfo[p.project_id]?.lastUpload || p.created_at)}</td>
                                <td style={{ position: "relative" }}>
                                    <button
                                        className="btn ghost"
                                        style={{ padding: "4px 8px" }}
                                        onClick={() => setMenuFor(menuFor === p.project_id ? null : p.project_id)}
                                    >
                                        <MoreVertical size={15} />
                                    </button>
                                    {menuFor === p.project_id && (
                                        <div className="dropdown-menu" onMouseLeave={() => setMenuFor(null)}>
                                            <Link to={`/projects/${p.project_id}`} onClick={() => setMenuFor(null)}>
                                                <FolderOpen size={13} /> Open
                                            </Link>
                                            <Link to={`/projects/${p.project_id}/compare`} onClick={() => setMenuFor(null)}>
                                                <ArrowUpDown size={13} /> Compare
                                            </Link>
                                        </div>
                                    )}
                                </td>
                            </tr>
                        ))}
                    </tbody>
                </table>
            )}

            {!loading && filtered.length > 0 && view === "cards" && (
                <div className="card-grid">
                    {filtered.map((p) => {
                        const info = versionInfo[p.project_id];
                        return (
                            <div
                                key={p.project_id}
                                className="card project-card"
                                onClick={() => navigate(`/projects/${p.project_id}`)}
                            >
                                <div className="project-card-head">
                                    <div style={{ minWidth: 0 }}>
                                        <div className="project-card-name">{p.project_name}</div>
                                        <div className="project-card-file">{p.original_filename}</div>
                                    </div>
                                    <span className="badge info">{p.total_versions}v</span>
                                </div>
                                <div className="project-card-meta">
                                    <span>{info?.files != null ? `${info.files} files` : "-"}</span>
                                    <span>Created <strong>{fmtDate(p.created_at)}</strong></span>
                                </div>
                                <div className="project-card-foot">
                                    <Link
                                        className="btn"
                                        style={{ padding: "6px 14px", fontSize: 12.5 }}
                                        to={`/projects/${p.project_id}`}
                                        onClick={(e) => e.stopPropagation()}
                                    >
                                        <FolderOpen size={13} /> Open Project
                                    </Link>
                                    <div style={{ position: "relative" }}>
                                        <button
                                            className="btn ghost"
                                            style={{ padding: "6px 8px" }}
                                            onClick={(e) => { e.stopPropagation(); setMenuFor(menuFor === p.project_id ? null : p.project_id); }}
                                        >
                                            <MoreVertical size={15} />
                                        </button>
                                        {menuFor === p.project_id && (
                                            <div className="dropdown-menu" onMouseLeave={() => setMenuFor(null)} onClick={(e) => e.stopPropagation()}>
                                                <Link to={`/projects/${p.project_id}`} onClick={() => setMenuFor(null)}>
                                                    <FolderOpen size={13} /> Open
                                                </Link>
                                                <Link to={`/projects/${p.project_id}/compare`} onClick={() => setMenuFor(null)}>
                                                    <ArrowUpDown size={13} /> Compare
                                                </Link>
                                            </div>
                                        )}
                                    </div>
                                </div>
                            </div>
                        );
                    })}
                </div>
            )}
        </div>
    );
}
