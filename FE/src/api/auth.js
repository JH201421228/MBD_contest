import axios from "axios";

import { signInWithPopup, signOut } from "firebase/auth";
import { auth, provider } from "@/firebase";

import getEnv from "@/utils/getEnv";

const API_BASE_URL = getEnv("BACK_API_URL"); // 백엔드 URL

/**
 * Google 팝업 로그인 + 백엔드 인증
 */
export const googleLogin = async () => {
    let firebaseUser = null;

    try {
        // 1. Firebase 로그인
        const result = await signInWithPopup(auth, provider);
        firebaseUser = result.user;

        // 2. Firebase ID Token 획득
        const idToken = await result.user.getIdToken();

        // console.log(idToken);

        // 3. 백엔드에 토큰 전송
        const response = await axios.post(
            `${API_BASE_URL}/api/auth/login`,
            {},
            {
                headers: {
                    Authorization: `Bearer ${idToken}`,
                },
            }
        );

        // 4. 백엔드에서 사용자 정보 반환 (예: 정보, 앱 설정 등)
        const userData = response.data;

        return {
            user: result.user,
            ...userData, // 백엔드에서 받은 추가 정보
        };
    } catch (error) {
        // console.log("Login fail: ", error);
        // 로그인 실패 로직 에러 페이지를 만들어보는건 어떨까?

        if (firebaseUser) {
            // console.log("Rolling back Firebase login...");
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
    await signOut(auth);
};
