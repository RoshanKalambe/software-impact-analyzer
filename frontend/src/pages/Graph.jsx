import { useEffect, useMemo, useState } from "react";
import { useParams, Link } from "react-router-dom";
import {
    ReactFlow,
    Background,
    Controls,
    MiniMap,
    Handle,
    Position,
} from "@xyflow/react";
import "@xyflow/react/dist/style.css";
import { Search, X } from "lucide-react";
import VersionSelect from "../components/VersionSelect";
import Breadcrumb from "../components/Breadcrumb";
import ProjectNav from "../components/ProjectNav";
import { getVersions, getDependencyGraph } from "../api/endpoints";

const TYPE_COLORS = {
    module: "#a7c7e7",
    class: "#f4c542",
    function: "#8fb8df",
    method: "#7e97b5",
    unknown: "#8493a8",
};

const TYPE_COLUMN = { module: 0, class: 1, method: 1, function: 2, unknown: 3 };
const NODE_TYPES = ["module", "class", "function", "method"];
const EDGE_STYLES = {
    calls: { color: "#a7c7e7", label: "calls" },
    imports: { color: "#c5dcf2", label: "imports" },
    defines: { color: "#8493a8", label: "defines" },
    inherits: { color: "#f4c542", label: "inherits" },
    depends_on: { color: "#b8c5d6", label: "depends on" },
    uses_class: { color: "#8fb8df", label: "uses class" },
};

function GraphNode({ data }) {
    return (
        <div className="graph-node" style={{ background: data.color, borderColor: data.selected ? "#f4c542" : "var(--border)" }}>
            <Handle type="target" position={Position.Left} className="graph-handle" />
            <Handle type="source" position={Position.Right} className="graph-handle" />
            {data.label}
        </div>
    );
}

const nodeTypes = { impact: GraphNode };

function layoutNodes(rawNodes) {
    const columns = {};
    return rawNodes.map((n) => {
        const col = TYPE_COLUMN[n.type] ?? 3;
        const row = columns[col] = (columns[col] ?? -1) + 1;
        const short = n.id.startsWith("module:") ? n.id.slice(7) : n.id;
        return {
            id: n.id,
            type: "impact",
            position: { x: col * 300, y: row * 100 },
            data: {
                label: `${n.type}: ${short}`,
                color: TYPE_COLORS[n.type] || TYPE_COLORS.unknown,
                rawType: n.type,
            },
        };
    });
}

export default function Graph() {
    const { projectId } = useParams();
    const [versions, setVersions] = useState([]);
    const [projectName, setProjectName] = useState("");
    const [versionId, setVersionId] = useState(null);
    const [data, setData] = useState(null);
    const [loading, setLoading] = useState(false);
    const [error, setError] = useState("");
    const [query, setQuery] = useState("");
    const [typeFilter, setTypeFilter] = useState(new Set(NODE_TYPES));
    const [selectedId, setSelectedId] = useState(null);

    useEffect(() => {
        getVersions(projectId)
            .then((r) => {
                setVersions(r.data.versions);
                setProjectName(r.data.project_name || "");
                if (r.data.versions.length > 0) {
                    setVersionId(r.data.versions[r.data.versions.length - 1].version_id);
                }
            })
            .catch(() => setError("Failed to load versions."));
    }, [projectId]);

    useEffect(() => {
        if (!versionId) return;
        setLoading(true);
        setError("");
        setSelectedId(null);
        getDependencyGraph(projectId, versionId)
            .then((r) => setData(r.data))
            .catch((e) => setError(e.response?.data?.detail || "Failed to load graph."))
            .finally(() => setLoading(false));
    }, [projectId, versionId]);

    const { nodes, edges, visibleIds } = useMemo(() => {
        if (!data) return { nodes: [], edges: [], visibleIds: new Set() };
        const q = query.trim().toLowerCase();
        const visible = data.graph.nodes.filter((n) => {
            if (!typeFilter.has(n.type)) return false;
            if (q && !n.id.toLowerCase().includes(q)) return false;
            return true;
        });
        const ids = new Set(visible.map((n) => n.id));
        const layouted = layoutNodes(visible).map((n) => ({
            ...n,
            data: { ...n.data, selected: n.id === selectedId },
        }));
        const es = data.graph.edges
            .filter((e) => ids.has(e.source) && ids.has(e.target))
            .map((e, i) => {
                const style = EDGE_STYLES[e.type] || { color: "#8493a8" };
                return {
                    id: `e${i}`,
                    source: e.source,
                    target: e.target,
                    label: e.type,
                    animated: e.type === "calls",
                    style: { stroke: style.color, strokeWidth: e.type === "calls" ? 2 : 1.5, opacity: 0.8 },
                    labelStyle: { fontSize: 10, fill: "#b8c5d6", fontFamily: "'Inter', sans-serif" },
                    labelBgStyle: { fill: "#1e2d45", fillOpacity: 0.92 },
                    labelBgPadding: [4, 2],
                    labelBgBorderRadius: 4,
                };
            });
        return { nodes: layouted, edges: es, visibleIds: ids };
    }, [data, query, typeFilter, selectedId]);

    const selectedNode = useMemo(() => {
        if (!data || !selectedId) return null;
        const node = data.graph.nodes.find((n) => n.id === selectedId);
        if (!node) return null;
        const outgoing = data.graph.edges.filter((e) => e.source === selectedId);
        const incoming = data.graph.edges.filter((e) => e.target === selectedId);
        return { node, outgoing, incoming };
    }, [data, selectedId]);

    const toggleType = (t) => {
        setTypeFilter((prev) => {
            const next = new Set(prev);
            if (next.has(t)) next.delete(t); else next.add(t);
            return next;
        });
    };

    return (
        <div className="graph-page">
            <Breadcrumb items={[{ label: "Projects", to: "/projects" }, { label: projectName || `Project #${projectId}`, to: `/projects/${projectId}` }, { label: "Graph" }]} />
            <ProjectNav projectId={projectId} projectName={projectName} />
            <h1>Dependency Graph</h1>
            <div className="card form inline">
                <VersionSelect versions={versions} value={versionId} onChange={setVersionId} />
                {data && (
                    <span className="muted">
                        {data.summary.total_nodes} nodes · {data.summary.total_edges} edges
                    </span>
                )}
            </div>

            {data && !loading && (
                <>
                    <div className="toolbar">
                        <div style={{ position: "relative", flex: 1, minWidth: 200, maxWidth: 340 }}>
                            <Search size={14} style={{ position: "absolute", left: 11, top: "50%", transform: "translateY(-50%)", color: "var(--text-dim)" }} />
                            <input
                                type="search"
                                placeholder="Search nodes..."
                                value={query}
                                onChange={(e) => setQuery(e.target.value)}
                                style={{ width: "100%", paddingLeft: 32 }}
                            />
                        </div>
                        {NODE_TYPES.map((t) => (
                            <button
                                key={t}
                                className={`btn ghost ${typeFilter.has(t) ? "" : ""}`}
                                style={{
                                    padding: "6px 12px", fontSize: 12.5,
                                    opacity: typeFilter.has(t) ? 1 : 0.45,
                                    borderColor: typeFilter.has(t) ? TYPE_COLORS[t] : undefined,
                                }}
                                onClick={() => toggleType(t)}
                            >
                                <span className="legend-swatch" style={{ background: TYPE_COLORS[t] }} />
                                {t}
                            </button>
                        ))}
                    </div>

                    <div className="legend" style={{ marginBottom: 10 }}>
                        {Object.entries(EDGE_STYLES).map(([k, v]) => (
                            <span key={k} className="legend-item">
                                <span className="legend-line" style={{ background: v.color }} />
                                {v.label}
                            </span>
                        ))}
                    </div>
                </>
            )}

            {loading && <p className="muted">Loading graph...</p>}
            {error && <p className="error">{error}</p>}

            {data && !loading && (
                <div style={{ display: "flex", gap: 14, flex: 1, minHeight: 0 }}>
                    <div className="graph-container card" style={{ flex: 1 }}>
                        <ReactFlow
                            nodes={nodes}
                            edges={edges}
                            nodeTypes={nodeTypes}
                            fitView
                            colorMode="dark"
                            onNodeClick={(_, node) => setSelectedId(node.id)}
                            onPaneClick={() => setSelectedId(null)}
                        >
                            <Background color="#0b1220" gap={24} />
                            <Controls />
                            <MiniMap />
                        </ReactFlow>
                    </div>

                    {selectedNode && (
                        <div className="card" style={{ width: 300, flexShrink: 0, alignSelf: "flex-start", maxHeight: "100%", overflowY: "auto" }}>
                            <div style={{ display: "flex", justifyContent: "space-between", alignItems: "flex-start", gap: 8 }}>
                                <div>
                                    <div style={{ fontFamily: "var(--mono)", fontSize: 13, fontWeight: 600, wordBreak: "break-all" }}>
                                        {selectedNode.node.id}
                                    </div>
                                    <span className="badge info" style={{ marginTop: 6 }}>{selectedNode.node.type}</span>
                                </div>
                                <button className="btn ghost" style={{ padding: 4 }} onClick={() => setSelectedId(null)}>
                                    <X size={14} />
                                </button>
                            </div>

                            <h4 style={{ marginTop: 16 }}>Source File</h4>
                            <div style={{ fontFamily: "var(--mono)", fontSize: 12, color: "var(--text-muted)", wordBreak: "break-all" }}>
                                {selectedNode.node.id.startsWith("module:")
                                    ? selectedNode.node.id.slice(7) + ".py"
                                    : selectedNode.node.id.split(".").slice(0, -1).join(".") + ".py"}
                            </div>

                            <h4>Depends On ({selectedNode.outgoing.length})</h4>
                            {selectedNode.outgoing.length === 0 ? (
                                <p className="muted" style={{ fontSize: 12.5 }}>None</p>
                            ) : (
                                <ul className="reason-list">
                                    {selectedNode.outgoing.map((e, i) => (
                                        <li key={i}>
                                            <span className="badge unchanged" style={{ marginRight: 6 }}>{e.type}</span>
                                            <code>{e.target}</code>
                                        </li>
                                    ))}
                                </ul>
                            )}

                            <h4>Used By ({selectedNode.incoming.length})</h4>
                            {selectedNode.incoming.length === 0 ? (
                                <p className="muted" style={{ fontSize: 12.5 }}>None</p>
                            ) : (
                                <ul className="reason-list">
                                    {selectedNode.incoming.map((e, i) => (
                                        <li key={i}>
                                            <span className="badge unchanged" style={{ marginRight: 6 }}>{e.type}</span>
                                            <code>{e.source}</code>
                                        </li>
                                    ))}
                                </ul>
                            )}
                        </div>
                    )}
                </div>
            )}

            <p className="muted"><Link to={`/projects/${projectId}`}>← Back to overview</Link></p>
        </div>
    );
}
