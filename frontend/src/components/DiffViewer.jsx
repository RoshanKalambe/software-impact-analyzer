import { useEffect, useState } from "react";
import { DiffEditor } from "@monaco-editor/react";
import { loader } from "@monaco-editor/react";
import { X, FileDiff } from "lucide-react";
import monaco from "../monacoSetup";
import { getFileDiff } from "../api/endpoints";
import { toast } from "./Toast";

loader.config({ monaco });

const STATUS_BADGE = {
    added: "added",
    deleted: "deleted",
    modified: "modified",
    unchanged: "unchanged",
};

export default function DiffViewer({ projectId, version1Id, version2Id, filePath, onClose }) {
    const [diff, setDiff] = useState(null);
    const [loading, setLoading] = useState(true);

    useEffect(() => {
        setLoading(true);
        setDiff(null);
        getFileDiff(projectId, version1Id, version2Id, filePath)
            .then((r) => setDiff(r.data.diff))
            .catch((e) => {
                toast.error(e.response?.data?.detail || "Failed to load file diff.");
                onClose();
            })
            .finally(() => setLoading(false));
    }, [projectId, version1Id, version2Id, filePath]); // eslint-disable-line react-hooks/exhaustive-deps

    const isPython = filePath.toLowerCase().endsWith(".py");
    const language = isPython ? "python" : "plaintext";

    return (
        <div className="diff-modal-backdrop" onClick={onClose}>
            <div className="diff-modal" onClick={(e) => e.stopPropagation()}>
                <div className="diff-modal-header">
                    <FileDiff size={16} color="#a7c7e7" />
                    <code style={{ fontSize: 13 }}>{filePath}</code>
                    {diff && (
                        <>
                            <span className={`badge ${STATUS_BADGE[diff.status] || ""}`}>{diff.status}</span>
                            <span className="muted" style={{ fontSize: 12 }}>
                                +{diff.stats.added} −{diff.stats.removed}
                                {diff.stats.changed ? ` ~${diff.stats.changed}` : ""}
                            </span>
                        </>
                    )}
                    <span style={{ flex: 1 }} />
                    <button className="btn ghost" style={{ padding: "5px 9px" }} onClick={onClose}>
                        <X size={16} />
                    </button>
                </div>
                <div className="diff-modal-body">
                    {loading ? (
                        <div className="muted" style={{ padding: 30, textAlign: "center" }}>Loading diff...</div>
                    ) : diff ? (
                        diff.status === "unchanged" ? (
                            <div className="diff-empty">No differences — files are identical.</div>
                        ) : (
                            <DiffEditor
                                height="62vh"
                                language={language}
                                original={diff.old_content}
                                modified={diff.new_content}
                                theme="sia-dark"
                                options={{
                                    readOnly: true,
                                    renderSideBySide: true,
                                    minimap: { enabled: false },
                                    fontSize: 12.5,
                                    fontFamily: "'JetBrains Mono', monospace",
                                    scrollBeyondLastLine: false,
                                    automaticLayout: true,
                                }}
                            />
                        )
                    ) : null}
                </div>
            </div>
        </div>
    );
}
