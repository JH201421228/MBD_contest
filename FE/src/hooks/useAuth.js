import { useState, useEffect } from "react";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { onAuthStateChanged } from "firebase/auth";
import { auth } from "@/firebase";
import { googleLogin, logout } from "@/api/auth";

/**
 * 현재 인증된 사용자 상태를 관리하는 훅
 * @returns {{ user: import("firebase/auth").User | null, loading: boolean }}
 */
export const useCurrentUser = () => {
    const [user, setUser] = useState(null);
    const [loading, setLoading] = useState(true);

    useEffect(() => {
        const unsubscribe = onAuthStateChanged(auth, (currentUser) => {
            setUser(currentUser);
            setLoading(false);
        });

        return () => unsubscribe();
    }, []);

    return { user, loading };
};

/**
 * Google 로그인 mutation 훅
 * @returns {import("@tanstack/react-query").UseMutationResult}
 */
export const useGoogleLogin = () => {
    const queryClient = useQueryClient();

    return useMutation({
        mutationFn: googleLogin,
        onSuccess: () => {
            // 로그인 성공 시 관련 쿼리 무효화
            queryClient.invalidateQueries({ queryKey: ["user"] });
        },
    });
};

/**
 * 로그아웃 mutation 훅
 * @returns {import("@tanstack/react-query").UseMutationResult}
 */
export const useLogout = () => {
    const queryClient = useQueryClient();

    return useMutation({
        mutationFn: logout,
        onSuccess: () => {
            console.log("로그아웃 성공");
            // 로그아웃 시 캐시 초기화
            queryClient.clear();
        },
        onError: (error) => {
            console.error("로그아웃 실패:", error.message);
        },
    });
};
