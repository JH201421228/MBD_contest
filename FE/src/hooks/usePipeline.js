import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import {
    getCasePipeline,
    startInterpretation,
    startQualityCheck,
    startReport,
    startSegmentation,
} from "@/api/pipeline";

const IN_FLIGHT_CASE_STATUSES = [
    "QUALITY_CHECKING",
    "SEGMENTING",
    "INTERPRETING",
    "REPORTING",
];

/**
 * Case 파이프라인 통합 상태.
 * 진행 중인 단계가 있으면 2초 간격으로 폴링한다 (03_SCREEN_SPEC).
 */
export const useCasePipeline = (caseId) =>
    useQuery({
        queryKey: ["pipeline", caseId],
        queryFn: () => getCasePipeline(caseId),
        enabled: Boolean(caseId),
        refetchInterval: (query) => {
            const status = query.state.data?.status;
            return status && IN_FLIGHT_CASE_STATUSES.includes(status) ? 2000 : false;
        },
    });

const useStageMutation = (caseId, mutationFn) => {
    const queryClient = useQueryClient();

    return useMutation({
        mutationFn,
        onSuccess: () => {
            queryClient.invalidateQueries({ queryKey: ["pipeline", caseId] });
            queryClient.invalidateQueries({ queryKey: ["cases"] });
        },
    });
};

export const useStartQualityCheck = (caseId) =>
    useStageMutation(caseId, () => startQualityCheck(caseId));

export const useStartSegmentation = (caseId) =>
    useStageMutation(caseId, () => startSegmentation(caseId));

export const useStartInterpretation = (caseId) =>
    useStageMutation(caseId, (options) => startInterpretation(caseId, options));

export const useStartReport = (caseId) =>
    useStageMutation(caseId, (options) => startReport(caseId, options));

/** API 에러에서 사용자에게 보여줄 문구를 뽑는다. */
export const describeError = (error) => {
    const payload = error?.response?.data?.error;
    if (!payload) return error?.message ?? "요청 처리 중 오류가 발생했습니다.";

    const messages = {
        VIDEO_REQUIRED: "먼저 영상을 업로드해야 합니다.",
        QUALITY_CHECK_REQUIRED: "품질 검사를 통과해야 분할을 실행할 수 있습니다.",
        SEGMENTATION_REQUIRED: "분할이 완료되어야 해석을 실행할 수 있습니다.",
        INTERPRETATION_REQUIRED: "해석이 완료되어야 리포트를 생성할 수 있습니다.",
        NPU_UNAVAILABLE: "추론 서버에 연결할 수 없습니다. 잠시 후 다시 시도해 주세요.",
        VLM_PROVIDER_ERROR: "외부 해석 서비스에 연결할 수 없습니다.",
    };

    return messages[payload.code] ?? payload.message ?? "요청 처리 중 오류가 발생했습니다.";
};
