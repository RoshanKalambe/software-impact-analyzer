import { NavLink } from "react-router-dom";
import { LayoutDashboard, History, GitCompareArrows, Radar, Waypoints, FolderOpen, FileSearch } from "lucide-react";

// Project-level sub-navigation. Rendered on project-scoped pages.
export default function ProjectNav({ projectId, projectName }) {
    const base = `/projects/${projectId}`;
    return (
        <div className="project-nav">
            {projectName && <span className="project-nav-name">{projectName}</span>}
            <NavLink to={base} end><LayoutDashboard size={14} /> Overview</NavLink>
            <NavLink to={`${base}/history`}><History size={14} /> Versions</NavLink>
            <NavLink to={`${base}/compare`}><GitCompareArrows size={14} /> Compare</NavLink>
            <NavLink to={`${base}/impact`}><Radar size={14} /> Impact</NavLink>
            <NavLink to={`${base}/graph`}><Waypoints size={14} /> Graph</NavLink>
            <NavLink to={`${base}/files`}><FileSearch size={14} /> Files</NavLink>
        </div>
    );
}
