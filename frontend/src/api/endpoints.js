import api from "./api";

// ---------- Projects ----------

export const listProjects = () => api.get("/projects");

export const uploadProject = (projectName, file, onProgress) => {
    const formData = new FormData();
    formData.append("project_name", projectName);
    formData.append("file", file);
    return api.post("/projects/upload", formData, {
        headers: { "Content-Type": "multipart/form-data" },
        onUploadProgress: onProgress
            ? (e) => onProgress(e.total ? Math.round((e.loaded / e.total) * 100) : 0)
            : undefined,
    });
};

export const getVersions = (projectId) =>
    api.get(`/projects/${projectId}/versions`);

export const uploadVersion = (projectId, file, onProgress) => {
    const formData = new FormData();
    formData.append("file", file);
    return api.post(`/projects/${projectId}/versions`, formData, {
        headers: { "Content-Type": "multipart/form-data" },
        onUploadProgress: onProgress
            ? (e) => onProgress(e.total ? Math.round((e.loaded / e.total) * 100) : 0)
            : undefined,
    });
};

// ---------- Analysis ----------

export const analyzeVersion = (projectId, versionId) =>
    api.post(`/projects/${projectId}/versions/${versionId}/analyze`);

export const getDependencyGraph = (projectId, versionId) =>
    api.get(`/projects/${projectId}/versions/${versionId}/graph`);

export const listVersionFiles = (projectId, versionId) =>
    api.get(`/projects/${projectId}/versions/${versionId}/files`);

export const getFileContent = (projectId, versionId, filePath) =>
    api.get(`/projects/${projectId}/versions/${versionId}/files/${filePath}/content`);

export const analyzeVersionFile = (projectId, versionId, filePath) =>
    api.get(`/projects/${projectId}/versions/${versionId}/files/${filePath}/analysis`);

// ---------- Comparison ----------

export const compareVersions = (projectId, v1, v2) =>
    api.get(`/projects/${projectId}/compare`, {
        params: { version1_id: v1, version2_id: v2 },
    });

export const compareVersionsAst = (projectId, v1, v2, includeUnchanged = false) =>
    api.get(`/projects/${projectId}/compare/ast`, {
        params: {
            version1_id: v1,
            version2_id: v2,
            include_unchanged: includeUnchanged,
        },
    });

export const getFileDiff = (projectId, v1, v2, filePath) =>
    api.get(`/projects/${projectId}/compare/file-diff`, {
        params: {
            version1_id: v1,
            version2_id: v2,
            file_path: filePath,
        },
    });

// ---------- Impact ----------

export const getImpact = (projectId, v1, v2) =>
    api.get(`/projects/${projectId}/impact`, {
        params: { version1_id: v1, version2_id: v2 },
    });

// ---------- Analysis History / Reports ----------

export const listAllAnalyses = () => api.get("/analyses");

export const listAnalyses = (projectId) =>
    api.get(`/projects/${projectId}/analyses`);

export const getAnalysis = (projectId, analysisId) =>
    api.get(`/projects/${projectId}/analyses/${analysisId}`);
