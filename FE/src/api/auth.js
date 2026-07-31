import { signInWithPopup, signOut } from "firebase/auth";

import { auth, provider } from "@/firebase";
import { IS_DEV_AUTH } from "@/utils/getEnv";
import apiClient from "./client";
import { DEFAULT_DEV_USER, devSignIn, devSignOut } from "./devAuth";

/**
 * 로그인 + 백엔드 인증
 *
 * dev 모드: Firebase 없이 고정 사용자로 로그인한 뒤 백엔드에 알린다.
 * firebase 모드: Google 팝업 로그인 → ID Token → 백엔드 검증.
 */
export const googleLogin = async () => {
    if (IS_DEV_AUTH) {
        const user = devSignIn(DEFAULT_DEV_USER);
        const { data } = await apiClient.post("/api/auth/login", {});
        return { user, ...data };
    }

    let firebaseUser = null;

    try {
        // 1. Firebase 로그인
        const result = await signInWithPopup(auth, provider);
        firebaseUser = result.user;

        // 2. 백엔드에 ID Token 전송 (인터셉터가 헤더를 붙인다)
        const { data } = await apiClient.post("/api/auth/login", {});

        return { user: result.user, ...data };
    } catch (error) {
        // 백엔드 검증이 실패하면 반쪽 로그인 상태를 남기지 않는다.
        if (firebaseUser) {
            await signOut(auth);
        }
        throw error;
    }
};

/**
 * 로그아웃
 * @returns {Promise<void>}
 */
export const logout = async () => {
    if (IS_DEV_AUTH) {
        devSignOut();
        return;
    }
    await signOut(auth);
};
