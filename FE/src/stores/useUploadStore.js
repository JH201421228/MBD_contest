import { create } from "zustand";

/**
 * 업로드 진행 상태 (화면 전환 중에도 유지되어야 하는 임시 상태).
 * 서버 상태는 React Query가 관리하므로 여기에는 넣지 않는다.
 */
export const useUploadStore = create((set) => ({
    file: null,
    percent: 0,
    state: "idle", // idle | uploading | paused | completing | done | error
    error: null,
    task: null,

    setFile: (file) => set({ file, percent: 0, state: "idle", error: null }),
    setTask: (task) => set({ task }),
    setProgress: (percent) => set({ percent }),
    setState: (state) => set({ state }),
    setError: (error) => set({ error, state: "error" }),
    reset: () => set({ file: null, percent: 0, state: "idle", error: null, task: null }),
}));
