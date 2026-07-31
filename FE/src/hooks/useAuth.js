import { useEffect, useState } from "react";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { onAuthStateChanged } from "firebase/auth";

import { googleLogin, logout } from "@/api/auth";
import { onDevAuthStateChanged } from "@/api/devAuth";
import { auth } from "@/firebase";
import { IS_DEV_AUTH } from "@/utils/getEnv";

/**
 * 현재 인증된 사용자 상태를 관리하는 훅
 * @returns {{ user: object | null, loading: boolean }}
 */
export const useCurrentUser = () => {
    const [user, setUser] = useState(null);
    const [loading, setLoading] = useState(true);

    useEffect(() => {
        const handle = (currentUser) => {
            setUser(currentUser);
            setLoading(false);
        };

        if (IS_DEV_AUTH) {
            return onDevAuthStateChanged(handle);
        }

        return onAuthStateChanged(auth, handle);
    }, []);

    return { user, loading };
};

/**
 * 로그인 mutation 훅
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
            queryClient.clear();
        },
        onError: (error) => {
            console.error("로그아웃 실패:", error.message);
        },
    });
};
