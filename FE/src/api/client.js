import axios from "axios";
import { auth } from "@/firebase";
import getEnv, { IS_DEV_AUTH } from "@/utils/getEnv";
import { devIdToken } from "./devAuth";

const API_BASE_URL = getEnv("BACK_API_URL");

/**
 * 인증된 API 요청을 위한 Axios 인스턴스
 * 모든 요청에 자동으로 Firebase ID Token을 추가합니다.
 */
const apiClient = axios.create({
    baseURL: API_BASE_URL,
    headers: {
        "Content-Type": "application/json",
    },
});

/** 현재 인증 모드에 맞는 토큰을 돌려준다. */
export const resolveIdToken = async () => {
    if (IS_DEV_AUTH) {
        return devIdToken();
    }
    const user = auth?.currentUser;
    if (!user) return null;
    // Firebase ID Token은 1시간마다 만료되므로, 매 요청마다 새로 가져옴
    return user.getIdToken();
};

/**
 * Request Interceptor
 * 모든 요청 전에 ID Token을 Authorization 헤더에 추가
 */
apiClient.interceptors.request.use(
    async (config) => {
        const token = await resolveIdToken();
        if (token) {
            config.headers.Authorization = `Bearer ${token}`;
        }
        return config;
    },
    (error) => {
        return Promise.reject(error);
    }
);

/**
 * Response Interceptor
 * 응답 에러 핸들링 (401 인증 에러 등)
 */
apiClient.interceptors.response.use(
    (response) => response,
    (error) => {
        if (error.response?.status === 401) {
            console.error("인증이 만료되었습니다. 다시 로그인해주세요.");
        }
        return Promise.reject(error);
    }
);

export { API_BASE_URL };
export default apiClient;
