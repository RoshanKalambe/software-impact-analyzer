import { useEffect, useState } from "react";
import { BrowserRouter, Routes, Route, NavLink } from "react-router-dom";
import { LayoutDashboard, FolderKanban, Upload, Settings, History, ChevronsLeft, ChevronsRight } from "lucide-react";
import Dashboard from "./pages/Dashboard";
import Projects from "./pages/Projects";
import UploadProject from "./pages/UploadProject";
import ProjectDetails from "./pages/ProjectDetails";
import VersionHistory from "./pages/VersionHistory";
import FileExplorer from "./pages/FileExplorer";
import AnalysisHistory from "./pages/AnalysisHistory";
import AnalysisReport from "./pages/AnalysisReport";
import Compare from "./pages/Compare";
import Impact from "./pages/Impact";
import Graph from "./pages/Graph";
import SettingsPage from "./pages/Settings";
import { ToastHost } from "./components/Toast";
import api from "./api/api";
import "./App.css";

function Sidebar() {
    const [collapsed, setCollapsed] = useState(
        () => localStorage.getItem("sia-sidebar-collapsed") === "1"
    );
    const [backend, setBackend] = useState({ ok: false, version: null });

    useEffect(() => {
        api.get("/")
            .then((r) => setBackend({ ok: true, version: r.data.version || null }))
            .catch(() => setBackend({ ok: false, version: null }));
    }, []);

    const toggle = () => {
        setCollapsed((c) => {
            localStorage.setItem("sia-sidebar-collapsed", c ? "0" : "1");
            return !c;
        });
    };

    const link = (to, icon, label, end) => (
        <NavLink to={to} end={end} data-tip={label}>
            {icon}
            <span className="nav-label">{label}</span>
        </NavLink>
    );

    return (
        <aside className={`sidebar ${collapsed ? "collapsed" : ""}`}>
            <div className="brand">
                <span className="brand-icon">SIA</span>
                <div className="brand-text">
                    <div className="brand-title">Impact Analyzer</div>
                    <div className="brand-sub">Change Analysis</div>
                </div>
                <button
                    className="collapse-btn"
                    onClick={toggle}
                    title={collapsed ? "Expand sidebar" : "Collapse sidebar"}
                >
                    {collapsed ? <ChevronsRight size={15} /> : <ChevronsLeft size={15} />}
                </button>
            </div>
            <nav className="nav">
                <div className="nav-group">
                    <div className="nav-section">Workspace</div>
                    {link("/", <LayoutDashboard size={16} />, "Dashboard", true)}
                    {link("/projects", <FolderKanban size={16} />, "Projects")}
                    {link("/upload", <Upload size={16} />, "Upload Project")}
                </div>
                <div className="nav-group">
                    <div className="nav-section">Analysis</div>
                    {link("/analyses", <History size={16} />, "Analysis History")}
                </div>
                <div className="nav-group">
                    <div className="nav-section">Preferences</div>
                    {link("/settings", <Settings size={16} />, "Settings")}
                </div>
            </nav>
            <div className="sidebar-footer">
                <span className={`status-dot ${backend.ok ? "ok" : "bad"}`} />
                <div className="sidebar-footer-text">
                    <div>{backend.ok ? "Backend connected" : "Backend offline"}</div>
                    <div className="sidebar-footer-sub">
                        Impact Analyzer{backend.version ? ` · v${backend.version}` : ""}
                    </div>
                </div>
            </div>
        </aside>
    );
}

function App() {
    return (
        <BrowserRouter>
            <div className="app">
                <Sidebar />
                <main className="content">
                    <Routes>
                        <Route path="/" element={<Dashboard />} />
                        <Route path="/projects" element={<Projects />} />
                        <Route path="/upload" element={<UploadProject />} />
                        <Route path="/projects/:projectId" element={<ProjectDetails />} />
                        <Route path="/projects/:projectId/history" element={<VersionHistory />} />
                        <Route path="/projects/:projectId/compare" element={<Compare />} />
                        <Route path="/projects/:projectId/impact" element={<Impact />} />
                        <Route path="/projects/:projectId/graph" element={<Graph />} />
                        <Route path="/projects/:projectId/files" element={<FileExplorer />} />
                        <Route path="/settings" element={<SettingsPage />} />
                        <Route path="/analyses" element={<AnalysisHistory />} />
                        <Route path="/reports/:projectId/:analysisId" element={<AnalysisReport />} />
                    </Routes>
                </main>
                <ToastHost />
            </div>
        </BrowserRouter>
    );
}

export default App;
