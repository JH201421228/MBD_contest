import apiClient from "./client";

/** Case 생성 */
export const createCase = async ({ title, viewType, notes }) => {
    const { data } = await apiClient.post("/api/cases", {
        title,
        view_type: viewType,
        notes: notes || null,
    });
    return data;
};

/** Case 목록 (페이지네이션) */
export const listCases = async ({ page = 1, size = 20, status, viewType, q } = {}) => {
    const { data } = await apiClient.get("/api/cases", {
        params: { page, size, status, view_type: viewType, q },
    });
    return data;
};

/** Case 상세 (영상 포함) */
export const getCase = async (caseId) => {
    const { data } = await apiClient.get(`/api/cases/${caseId}`);
    return data;
};

/** Case soft delete */
export const deleteCase = async (caseId) => {
    await apiClient.delete(`/api/cases/${caseId}`);
};

/** Job 상태 조회 (폴링용) */
export const getJob = async (jobId) => {
    const { data } = await apiClient.get(`/api/jobs/${jobId}`);
    return data;
};
