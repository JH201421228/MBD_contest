import { ref, uploadBytesResumable } from "firebase/storage";

import { storage } from "@/firebase";
import { IS_DEV_AUTH } from "@/utils/getEnv";
import apiClient from "./client";

/**
 * 서버에서 Firebase Storage 업로드 경로를 발급받는다.
 * 경로 선두에 uid가 들어가며, Storage Rules가 이를 강제한다.
 */
export const requestUploadPath = async (caseId, file) => {
    const { data } = await apiClient.post(`/api/cases/${caseId}/videos/upload-path`, {
        filename: file.name,
        content_type: file.type,
        size_bytes: file.size,
    });
    return data;
};

/**
 * dev 모드 업로드: 백엔드의 /api/dev/storage로 직접 PUT 한다.
 * Firebase SDK가 없으므로 axios의 업로드 진행률 이벤트를 사용한다.
 */
const startDevUpload = ({ objectKey, file, onProgress }) => {
    const controller = new AbortController();

    const promise = apiClient
        .put(`/api/dev/storage/${objectKey}`, file, {
            headers: { "Content-Type": file.type },
            signal: controller.signal,
            onUploadProgress: (event) => {
                if (!onProgress) return;
                const total = event.total ?? file.size;
                onProgress({
                    percent: total ? Math.round((event.loaded / total) * 100) : 0,
                    transferred: event.loaded,
                    total,
                    state: "running",
                });
            },
        })
        .then(() => undefined);

    return {
        promise,
        task: {
            cancel: () => controller.abort(),
            pause: () => false,
            resume: () => false,
        },
    };
};

/**
 * Firebase Storage 재개 가능 업로드.
 *
 * 2GB급 파일은 단일 PUT으로 올리면 중간에 끊길 때 처음부터 다시 올려야 하므로
 * SDK의 resumable upload를 사용한다.
 *
 * @returns {{ promise: Promise<void>, task: object }}
 */
export const startResumableUpload = ({ objectKey, file, onProgress }) => {
    if (IS_DEV_AUTH) {
        return startDevUpload({ objectKey, file, onProgress });
    }

    const storageRef = ref(storage, objectKey);
    const task = uploadBytesResumable(storageRef, file, { contentType: file.type });

    const promise = new Promise((resolve, reject) => {
        task.on(
            "state_changed",
            (snapshot) => {
                if (!onProgress) return;
                const percent = snapshot.totalBytes
                    ? Math.round((snapshot.bytesTransferred / snapshot.totalBytes) * 100)
                    : 0;
                onProgress({
                    percent,
                    transferred: snapshot.bytesTransferred,
                    total: snapshot.totalBytes,
                    state: snapshot.state,
                });
            },
            (error) => reject(error),
            () => resolve()
        );
    });

    return { promise, task };
};

/** 업로드 완료를 서버에 알리고 metadata job을 시작시킨다. */
export const completeUpload = async (caseId, { objectKey, file, checksum }) => {
    const { data } = await apiClient.post(`/api/cases/${caseId}/videos/complete`, {
        object_key: objectKey,
        original_filename: file.name,
        content_type: file.type,
        size_bytes: file.size,
        checksum_sha256: checksum ?? null,
    });
    return data;
};

/** 브라우저에서 SHA-256 체크섬 계산 (WebCrypto) */
export const computeSha256 = async (file) => {
    if (!window.crypto?.subtle) return null;
    const buffer = await file.arrayBuffer();
    const digest = await window.crypto.subtle.digest("SHA-256", buffer);
    return Array.from(new Uint8Array(digest))
        .map((b) => b.toString(16).padStart(2, "0"))
        .join("");
};
