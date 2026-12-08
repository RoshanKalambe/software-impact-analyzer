import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { Moon, Server, Info, FolderKanban } from "lucide-react";
import Breadcrumb from "../components/Breadcrumb";
import PageHeader from "../components/PageHeader";
import api from "../api/api";
import { listProjects } from "../api/endpoints";

export default function Settings() {
    const [status, setStatus] = useState("Checking...");
    const [projectCount, setProjectCount] = useState(null);

    useEffect(() => {
        api.get("/health")
            .then((r) => setStatus(r.data.status))
            .catch(() => setStatus("Disconnected"));
        listProjects()
            .then((r) => setProjectCount(r.data.projects.length))
            .catch(() => setProjectCount(null));
    }, []);

    return (
        <div>
            <Breadcrumb items={[{ label: "Settings" }]} />
            <PageHeader title="Settings" subtitle="Application preferences and status" />

            <h2>Appearance</h2>
            <div className="card" style={{ maxWidth: 480, display: "flex", alignItems: "center", gap: 14 }}>
                <Moon size={18} color="#a7c7e7" />
                <div style={{ flex: 1 }}>
                    <div style={{ fontWeight: 600, fontSize: 14 }}>Theme</div>
                    <div className="muted" style={{ fontSize: 12.5 }}>Dark developer theme</div>
                </div>
                <span className="badge info">Dark</span>
            </div>
            <p className="muted" style={{ fontSize: 12.5, marginTop: 8 }}>
                The application uses a single dark theme optimized for long analysis sessions.
            </p>

            <h2>Backend Connection</h2>
            <div className="card" style={{ maxWidth: 480, display: "flex", alignItems: "center", gap: 14 }}>
                <Server size={18} color={status === "Healthy" ? "#22c55e" : "#ef4444"} />
                <div style={{ flex: 1 }}>
                    <div style={{ fontWeight: 600, fontSize: 14 }}>API Server</div>
                    <div className="muted" style={{ fontSize: 12.5, fontFamily: "var(--mono)" }}>http://127.0.0.1:8000</div>
                </div>
                <span className={`badge ${status === "Healthy" ? "added" : "deleted"}`}>{status}</span>
            </div>

            <h2>Application</h2>
            <div className="card" style={{ maxWidth: 480 }}>
                <div style={{ display: "flex", alignItems: "center", gap: 10, marginBottom: 10 }}>
                    <Info size={16} color="#b8c5d6" />
                    <span style={{ fontWeight: 600, fontSize: 14 }}>Software Impact Analyzer</span>
                </div>
                <table className="table" style={{ border: "none" }}>
                    <tbody>
                        <tr><td className="muted">Version</td><td>1.0.0</td></tr>
                        <tr><td className="muted">Frontend</td><td>React + Vite</td></tr>
                        <tr><td className="muted">Backend</td><td>FastAPI + SQLAlchemy</td></tr>
                        <tr><td className="muted">Projects</td><td>{projectCount ?? "—"}</td></tr>
                    </tbody>
                </table>
            </div>

            <h2>Quick Links</h2>
            <div className="actions">
                <Link className="btn" to="/projects"><FolderKanban size={15} /> Manage Projects</Link>
            </div>
        </div>
    );
}
