function getEnv(key) {
    const value = import.meta.env[`VITE_${key}`];
    if (typeof value === "undefined") {
        throw new Error(`Environment variable VITE_${key} is not defined`);
    }
    return value;
}

/** 없으면 기본값을 돌려준다 (선택적 설정용). */
export function getEnvOptional(key, fallback = undefined) {
    const value = import.meta.env[`VITE_${key}`];
    return typeof value === "undefined" || value === "" ? fallback : value;
}

/**
 * dev 모드에서는 Firebase를 초기화하지 않고 고정 사용자로 로그인한다.
 * 로컬에서 Firebase 프로젝트 없이 전체 흐름을 확인하기 위한 것이다.
 */
export const AUTH_MODE = getEnvOptional("AUTH_MODE", "firebase");
export const IS_DEV_AUTH = AUTH_MODE === "dev";

export default getEnv;
