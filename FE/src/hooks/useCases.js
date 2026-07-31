import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { createCase, deleteCase, getCase, getJob, listCases } from "@/api/cases";
import { IN_FLIGHT_JOB_STATUSES } from "@/constants/enums";

export const useCaseList = (params = {}) =>
    useQuery({
        queryKey: ["cases", params],
        queryFn: () => listCases(params),
    });

export const useCase = (caseId) =>
    useQuery({
        queryKey: ["cases", caseId],
        queryFn: () => getCase(caseId),
        enabled: Boolean(caseId),
    });

export const useCreateCase = () => {
    const queryClient = useQueryClient();

    return useMutation({
        mutationFn: createCase,
        onSuccess: () => {
            queryClient.invalidateQueries({ queryKey: ["cases"] });
        },
    });
};

export const useDeleteCase = () => {
    const queryClient = useQueryClient();

    return useMutation({
        mutationFn: deleteCase,
        onSuccess: () => {
            queryClient.invalidateQueries({ queryKey: ["cases"] });
        },
    });
};

/**
 * Job 진행 상태 폴링.
 * 03_SCREEN_SPEC에 따라 2초 간격이며, 완료되면 폴링을 멈춘다.
 */
export const useJobPolling = (jobId, { enabled = true } = {}) =>
    useQuery({
        queryKey: ["jobs", jobId],
        queryFn: () => getJob(jobId),
        enabled: Boolean(jobId) && enabled,
        refetchInterval: (query) => {
            const status = query.state.data?.status;
            return status && IN_FLIGHT_JOB_STATUSES.includes(status) ? 2000 : false;
        },
    });
