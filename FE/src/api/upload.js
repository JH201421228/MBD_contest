import { ref, uploadBytesResumable } from "firebase/storage";

import apiClient from "./client";
import { storage } from "@/firebase";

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
 * Firebase Storage 재개 가능 업로드.
 *
 * 2GB급 파일은 단일 PUT으로 올리면 중간에 끊길 때 처음부터 다시 올려야 하므로
 * SDK의 resumable upload를 사용한다.
 *
 * @returns {{ promise: Promise<void>, task: import("firebase/storage").UploadTask }}
 */
export const startResumableUpload = ({ objectKey, file, onProgress }) => {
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
