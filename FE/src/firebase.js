// Firebase 초기화.
//
// VITE_AUTH_MODE=dev 이면 Firebase를 아예 초기화하지 않는다.
// 로컬에서 Firebase 프로젝트 없이 전체 흐름을 확인할 수 있게 하기 위한 것이며,
// 이 경우 auth/storage export는 null이다.

import { initializeApp } from "firebase/app";
import { getAuth, GoogleAuthProvider } from "firebase/auth";
import { getStorage } from "firebase/storage";
import getEnv, { IS_DEV_AUTH } from "./utils/getEnv";

let app = null;
let auth = null;
let storage = null;
let provider = null;

if (!IS_DEV_AUTH) {
    const firebaseConfig = {
        apiKey: getEnv("FIREBASE_API_KEY"),
        authDomain: getEnv("FIREBASE_AUTH_DOMAIN"),
        projectId: getEnv("FIREBASE_PROJECT_ID"),
        storageBucket: getEnv("FIREBASE_STORAGE_BUCKET"),
        messagingSenderId: getEnv("FIREBASE_MESSAGING_SENDER_ID"),
        appId: getEnv("FIREBASE_APP_ID"),
    };

    app = initializeApp(firebaseConfig);
    auth = getAuth(app);
    storage = getStorage(app);
    provider = new GoogleAuthProvider();
}

export { auth, storage, provider };
export default app;
