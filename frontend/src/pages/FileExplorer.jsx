import { useEffect, useMemo, useState } from "react";
import { useParams } from "react-router-dom";
import { FileCode2, FileText, Folder, FolderOpen, ChevronRight, ChevronDown, Braces } from "lucide-react";
import Breadcrumb from "../components/Breadcrumb";
import ProjectNav from "../components/ProjectNav";
import VersionSelect from "../components/VersionSelect";
import Skeleton from "../components/Skeleton";
import EmptyState from "../components/EmptyState";
import { toast } from "../components/Toast";
import { getVersions, listVersionFiles, getFileContent, analyzeVersionFile } from "../api/endpoints";

function formatSize(bytes) {
    if (bytes < 1024) return `${bytes} B`;
    if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
    return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
}

// Build a nested tree from flat file paths.
function buildTree(files) {
    const root = { dirs: {}, files: [] };
    files.forEach((f) => {
        const parts = f.path.split("/");
        let node = root;
        parts.slice(0, -1).forEach((dir) => {
            node.dirs[dir] = node.dirs[dir] || { dirs: {}, files: [] };
            node = node.dirs[dir];
        });
        node.files.push(f);
    });
    return root;
}

function TreeNode({ name, node, prefix, selected, onSelect, depth = 0 }) {
    const [open, setOpen] = useState(depth < 2);
    const dirs = Object.keys(node.dirs).sort();
    const files = [...node.files].sort((a, b) => a.path.localeCompare(b.path));

    return (
        <div>
            {dirs.map((d) => (
                <div key={d}>
                    <div
                        className="explorer-item"
                        style={{ paddingLeft: 8 + depth * 14 }}
                        onClick={() => setOpen(!open)}
                    >
                        {open ? <ChevronDown size={12} /> : <ChevronRight size={12} />}
                        {open ? <FolderOpen size={14} color="#f4c542" /> : <Folder size={14} color="#f4c542" />}
                        {d}
                    </div>
                    {open && (
                        <TreeNode
                            name={d}
                            node={node.dirs[d]}
                            prefix={`${prefix}${d}/`}
                            selected={selected}
                            onSelect={onSelect}
                            depth={depth + 1}
                        />
                    )}
                </div>
            ))}
            {files.map((f) => (
                <div
                    key={f.path}
                    className={`explorer-item ${selected === f.path ? "active" : ""}`}
                    style={{ paddingLeft: 8 + depth * 14 + 14 }}
                    onClick={() => onSelect(f)}
                    title={f.path}
                >
                    {f.is_python
                        ? <FileCode2 size={14} color="#a7c7e7" />
                        : <FileText size={14} color="#8493a8" />}
                    <span style={{ overflow: "hidden", textOverflow: "ellipsis" }}>{f.path.split("/").pop()}</span>
                    <span className="muted" style={{ marginLeft: "auto", paddingLeft: 8 }}>{formatSize(f.size)}</span>
                </div>
            ))}
        </div>
    );
}

export default function FileExplorer() {
    const { projectId } = useParams();
    const [versions, setVersions] = useState([]);
    const [projectName, setProjectName] = useState("");
    const [versionId, setVersionId] = useState(null);
    const [files, setFiles] = useState([]);
    const [selected, setSelected] = useState(null);
    const [content, setContent] = useState(null);
    const [astInfo, setAstInfo] = useState(null);
    const [loadingFiles, setLoadingFiles] = useState(false);
    const [loadingContent, setLoadingContent] = useState(false);

    useEffect(() => {
        getVersions(projectId)
            .then((r) => {
                setVersions(r.data.versions);
                setProjectName(r.data.project_name || "");
                if (r.data.versions.length) {
                    setVersionId(r.data.versions[r.data.versions.length - 1].version_id);
                }
            })
            .catch(() => toast.error("Failed to load versions."));
    }, [projectId]);

    useEffect(() => {
        if (!versionId) return;
        setLoadingFiles(true);
        setSelected(null);
        setContent(null);
        setAstInfo(null);
        listVersionFiles(projectId, versionId)
            .then((r) => setFiles(r.data.files))
            .catch(() => toast.error("Failed to load file list."))
            .finally(() => setLoadingFiles(false));
    }, [projectId, versionId]);

    const openFile = async (f) => {
        setSelected(f.path);
        setContent(null);
        setAstInfo(null);
        setLoadingContent(true);
        try {
            const r = await getFileContent(projectId, versionId, f.path);
            setContent(r.data);
        } catch {
            toast.error("Failed to load file content.");
        } finally {
            setLoadingContent(false);
        }
    };

    const runAst = async () => {
        if (!selected) return;
        try {
            const r = await analyzeVersionFile(projectId, versionId, selected);
            const a = r.data.analysis;
            setAstInfo({
                functions: Object.keys(a.functions || {}).length,
                methods: Object.keys(a.methods || {}).length,
                classes: (a.classes || []).length,
                imports: (a.imports || []).length,
            });
        } catch {
            toast.error("AST analysis failed for this file.");
        }
    };

    const tree = useMemo(() => buildTree(files), [files]);
    const lines = useMemo(
        () => (content?.content || "").split("\n"),
        [content]
    );

    return (
        <div>
            <Breadcrumb items={[
                { label: "Projects", to: "/projects" },
                { label: projectName || `Project #${projectId}`, to: `/projects/${projectId}` },
                { label: "File Explorer" },
            ]} />
            <ProjectNav projectId={projectId} projectName={projectName} />
            <h1>File Explorer</h1>

            <div className="card form inline" style={{ marginBottom: 16 }}>
                <VersionSelect versions={versions} value={versionId} onChange={setVersionId} label="Version" />
                <span className="muted">{files.length} file(s)</span>
            </div>

            {loadingFiles ? (
                <Skeleton height={300} />
            ) : files.length === 0 ? (
                <EmptyState title="No files" message="This version has no files." />
            ) : (
                <div className="explorer">
                    <div className="explorer-tree">
                        <TreeNode name="" node={tree} prefix="" selected={selected} onSelect={(f) => openFile(f)} />
                    </div>
                    <div className="explorer-content">
                        {!selected ? (
                            <div className="diff-empty">Select a file to view its contents.</div>
                        ) : loadingContent ? (
                            <div style={{ padding: 20 }}><Skeleton height={20} /><Skeleton height={20} style={{ marginTop: 10 }} /><Skeleton height={20} style={{ marginTop: 10 }} /></div>
                        ) : content ? (
                            <>
                                <div className="diff-header">
                                    <code>{content.path}</code>
                                    <span className="muted">{formatSize(content.size)}{content.truncated ? " (truncated)" : ""}</span>
                                    <span style={{ flex: 1 }} />
                                    {selected.endsWith(".py") && (
                                        <button className="btn ghost" style={{ padding: "4px 10px", fontSize: 12 }} onClick={runAst}>
                                            <Braces size={13} /> AST Info
                                        </button>
                                    )}
                                </div>
                                {astInfo && (
                                    <div className="diff-header" style={{ gap: 16 }}>
                                        <span className="badge info">{astInfo.functions} functions</span>
                                        <span className="badge info">{astInfo.methods} methods</span>
                                        <span className="badge info">{astInfo.classes} classes</span>
                                        <span className="badge info">{astInfo.imports} imports</span>
                                    </div>
                                )}
                                {content.is_text ? (
                                    <pre className="code-view">
                                        {lines.map((l, i) => (
                                            <div className="code-line" key={i}>
                                                <span className="code-line-num">{i + 1}</span>
                                                <span className="code-line-text">{l || " "}</span>
                                            </div>
                                        ))}
                                    </pre>
                                ) : (
                                    <div className="diff-empty">Binary file — preview not available.</div>
                                )}
                            </>
                        ) : null}
                    </div>
                </div>
            )}
        </div>
    );
}
