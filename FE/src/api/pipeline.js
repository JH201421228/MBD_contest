import apiClient from "./client";

/** Case의 모든 단계 상태를 한 번에 가져온다. */
export const getCasePipeline = async (caseId) => {
    const { data } = await apiClient.get(`/api/cases/${caseId}/pipeline`);
    return data;
};

// --- Quality ---

export const startQualityCheck = async (caseId) => {
    const { data } = await apiClient.post(`/api/cases/${caseId}/quality-checks`);
    return data;
};

export const getQualityCheck = async (id) => {
    const { data } = await apiClient.get(`/api/quality-checks/${id}`);
    return data;
};

// --- Segmentation ---

export const startSegmentation = async (caseId) => {
    const { data } = await apiClient.post(`/api/cases/${caseId}/segmentations`);
    return data;
};

export const getSegmentation = async (id) => {
    const { data } = await apiClient.get(`/api/segmentations/${id}`);
    return data;
};

// --- Interpretation ---

export const startInterpretation = async (caseId, { segmentationId, language } = {}) => {
    const { data } = await apiClient.post(`/api/cases/${caseId}/interpretations`, {
        segmentation_id: segmentationId ?? null,
        language: language ?? "ko-KR",
    });
    return data;
};

export const getInterpretation = async (id) => {
    const { data } = await apiClient.get(`/api/interpretations/${id}`);
    return data;
};

export const getInterpretationRaw = async (id) => {
    const { data } = await apiClient.get(`/api/interpretations/${id}/raw`);
    return data;
};

// --- Report ---

export const startReport = async (caseId, { interpretationId, format, language } = {}) => {
    const { data } = await apiClient.post(`/api/cases/${caseId}/reports`, {
        interpretation_id: interpretationId ?? null,
        format: format ?? "HTML",
        language: language ?? "ko-KR",
    });
    return data;
};

export const getReport = async (id) => {
    const { data } = await apiClient.get(`/api/reports/${id}`);
    return data;
};
