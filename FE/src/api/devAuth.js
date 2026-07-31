/**
 * 로컬 개발용 가짜 인증.
 *
 * Firebase를 초기화하지 않고 sessionStorage에 로그인 상태만 남긴다.
 * 백엔드는 AUTH_MODE=dev일 때 `Bearer dev:<uid>` 토큰을 그대로 신뢰한다.
 */

const STORAGE_KEY = "echomi.devUser";

const DEFAULT_DEV_USER = {
    uid: "dev-researcher",
    email: "researcher@localhost",
    displayName: "로컬 연구자",
    photoURL: null,
};

const listeners = new Set();

export const getDevUser = () => {
    try {
        const raw = sessionStorage.getItem(STORAGE_KEY);
        return raw ? JSON.parse(raw) : null;
    } catch {
        return null;
    }
};

const notify = () => {
    const user = getDevUser();
    listeners.forEach((listener) => listener(user));
};

export const devSignIn = (user = DEFAULT_DEV_USER) => {
    sessionStorage.setItem(STORAGE_KEY, JSON.stringify(user));
    notify();
    return user;
};

export const devSignOut = () => {
    sessionStorage.removeItem(STORAGE_KEY);
    notify();
};

/** onAuthStateChanged와 같은 형태의 구독 API */
export const onDevAuthStateChanged = (callback) => {
    listeners.add(callback);
    // 구독 즉시 현재 상태를 한 번 알린다 (Firebase와 동일한 동작).
    callback(getDevUser());
    return () => listeners.delete(callback);
};

export const devIdToken = () => {
    const user = getDevUser();
    return user ? `dev:${user.uid}` : null;
};

export { DEFAULT_DEV_USER };
