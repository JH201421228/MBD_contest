import { useRef, useState } from "react";
import { useNavigate } from "react-router-dom";

import { completeUpload, requestUploadPath, startResumableUpload } from "@/api/upload";
import LoadingSpinner from "@/components/LoadingSpinner/LoadingSpinner";
import {
    ALLOWED_VIDEO_EXTENSIONS,
    MAX_UPLOAD_BYTES,
    ViewType,
} from "@/constants/enums";
import { useCreateCase, useJobPolling } from "@/hooks/useCases";
import { useUploadStore } from "@/stores/useUploadStore";
import { formatBytes } from "@/utils/format";
import styles from "./UploadPage.module.css";

const ACCEPT = ALLOWED_VIDEO_EXTENSIONS.map((ext) => `.${ext}`).join(",");

function validateFile(file) {
    const ext = file.name.split(".").pop()?.toLowerCase();
    if (!ext || !ALLOWED_VIDEO_EXTENSIONS.includes(ext)) {
        return `지원하지 않는 형식입니다. (${ALLOWED_VIDEO_EXTENSIONS.join(", ")}만 가능)`;
    }
    if (file.size > MAX_UPLOAD_BYTES) {
        return `파일이 너무 큽니다. 최대 ${formatBytes(MAX_UPLOAD_BYTES)}까지 업로드할 수 있습니다.`;
    }
    if (file.size === 0) {
        return "빈 파일은 업로드할 수 없습니다.";
    }
    return null;
}

function describeUploadError(error) {
    const code = error?.code || error?.response?.data?.error?.code;
    if (code === "storage/unauthorized") {
        return "저장소 접근 권한이 없습니다. 다시 로그인한 뒤 시도해 주세요.";
    }
    if (code === "storage/canceled") {
        return "업로드를 취소했습니다.";
    }
    if (code === "storage/retry-limit-exceeded") {
        return "네트워크가 불안정해 업로드가 중단되었습니다. 다시 시도해 주세요.";
    }
    return (
        error?.response?.data?.error?.message ||
        error?.message ||
        "업로드 중 오류가 발생했습니다."
    );
}

function UploadPage() {
    const navigate = useNavigate();
    const fileInputRef = useRef(null);
    const [title, setTitle] = useState("");
    const [viewType, setViewType] = useState(ViewType.A4C);
    const [notes, setNotes] = useState("");
    const [isDragging, setIsDragging] = useState(false);
    const [jobId, setJobId] = useState(null);
    const [previewUrl, setPreviewUrl] = useState(null);

    const createCaseMutation = useCreateCase();
    const upload = useUploadStore();
    const jobQuery = useJobPolling(jobId);

    const isBusy = ["uploading", "completing"].includes(upload.state);

    const handleFile = (file) => {
        if (!file) return;
        const message = validateFile(file);
        if (message) {
            upload.setError(new Error(message));
            return;
        }
        if (previewUrl) URL.revokeObjectURL(previewUrl);
        setPreviewUrl(URL.createObjectURL(file));
        upload.setFile(file);
        if (!title) setTitle(file.name.replace(/\.[^.]+$/, ""));
    };

    const handleDrop = (event) => {
        event.preventDefault();
        setIsDragging(false);
        handleFile(event.dataTransfer.files?.[0]);
    };

    const handleSubmit = async (event) => {
        event.preventDefault();
        if (!upload.file || isBusy) return;

        try {
            upload.setState("uploading");
            upload.setProgress(0);

            const createdCase = await createCaseMutation.mutateAsync({
                title: title.trim() || upload.file.name,
                viewType,
                notes,
            });

            const { object_key: objectKey } = await requestUploadPath(
                createdCase.id,
                upload.file
            );

            const { promise, task } = startResumableUpload({
                objectKey,
                file: upload.file,
                onProgress: ({ percent }) => upload.setProgress(percent),
            });
            upload.setTask(task);

            await promise;

            upload.setState("completing");
            const result = await completeUpload(createdCase.id, {
                objectKey,
                file: upload.file,
            });

            setJobId(result.job_id);
            upload.setState("done");
        } catch (error) {
            upload.setError(new Error(describeUploadError(error)));
        }
    };

    const handleCancel = () => {
        upload.task?.cancel();
        upload.reset();
        setJobId(null);
    };

    return (
        <div className={styles.page}>
            <header className={styles.header}>
                <h1 className={styles.title}>Upload</h1>
                <p className={styles.subtitle}>
                    A4C 심장초음파 cine video를 업로드하면 품질 검사 단계로 이어집니다.
                </p>
            </header>

            <form className={styles.form} onSubmit={handleSubmit}>
                <div className={styles.field}>
                    <label className={styles.label} htmlFor="case-title">
                        Case 제목
                    </label>
                    <input
                        id="case-title"
                        className={styles.input}
                        value={title}
                        onChange={(event) => setTitle(event.target.value)}
                        placeholder="예: A4C Demo 001"
                        maxLength={200}
                        disabled={isBusy}
                    />
                </div>

                <div className={styles.field}>
                    <label className={styles.label} htmlFor="view-type">
                        View
                    </label>
                    <select
                        id="view-type"
                        className={styles.input}
                        value={viewType}
                        onChange={(event) => setViewType(event.target.value)}
                        disabled={isBusy}
                    >
                        <option value={ViewType.A4C}>A4C</option>
                        <option value={ViewType.A2C}>A2C (Beta)</option>
                    </select>
                </div>

                <div
                    className={`${styles.dropzone} ${isDragging ? styles.dropzoneActive : ""}`}
                    onDragOver={(event) => {
                        event.preventDefault();
                        setIsDragging(true);
                    }}
                    onDragLeave={() => setIsDragging(false)}
                    onDrop={handleDrop}
                    onClick={() => !isBusy && fileInputRef.current?.click()}
                    role="button"
                    tabIndex={0}
                    onKeyDown={(event) => {
                        if (event.key === "Enter" || event.key === " ") {
                            fileInputRef.current?.click();
                        }
                    }}
                >
                    <input
                        ref={fileInputRef}
                        type="file"
                        accept={ACCEPT}
                        className={styles.hiddenInput}
                        onChange={(event) => handleFile(event.target.files?.[0])}
                        disabled={isBusy}
                    />
                    {upload.file ? (
                        <div className={styles.fileInfo}>
                            <p className={styles.fileName}>{upload.file.name}</p>
                            <p className={styles.fileMeta}>{formatBytes(upload.file.size)}</p>
                        </div>
                    ) : (
                        <p className={styles.dropHint}>
                            파일을 끌어다 놓거나 클릭해서 선택하세요
                            <br />
                            <span className={styles.dropSub}>
                                {ALLOWED_VIDEO_EXTENSIONS.join(", ")} · 최대{" "}
                                {formatBytes(MAX_UPLOAD_BYTES)}
                            </span>
                        </p>
                    )}
                </div>

                {previewUrl ? (
                    <video className={styles.preview} src={previewUrl} controls muted />
                ) : null}

                <div className={styles.field}>
                    <label className={styles.label} htmlFor="notes">
                        메모
                    </label>
                    <textarea
                        id="notes"
                        className={styles.textarea}
                        value={notes}
                        onChange={(event) => setNotes(event.target.value)}
                        maxLength={2000}
                        rows={3}
                        disabled={isBusy}
                    />
                </div>

                {isBusy ? (
                    <div className={styles.progressBlock}>
                        <div className={styles.progressBar}>
                            <div
                                className={styles.progressFill}
                                style={{ width: `${upload.percent}%` }}
                            />
                        </div>
                        <p className={styles.progressLabel}>
                            {upload.state === "completing"
                                ? "업로드 완료 처리 중..."
                                : `업로드 중 ${upload.percent}%`}
                        </p>
                    </div>
                ) : null}

                {upload.error ? (
                    <p className={styles.error} role="alert">
                        {upload.error.message}
                    </p>
                ) : null}

                {jobId ? (
                    <div className={styles.jobBlock}>
                        {jobQuery.data?.status === "SUCCEEDED" ? (
                            <p className={styles.jobDone}>
                                메타데이터 추출이 완료되었습니다. 품질 검사를 진행할 수 있습니다.
                            </p>
                        ) : jobQuery.data?.status === "FAILED" ? (
                            <p className={styles.error} role="alert">
                                메타데이터 추출에 실패했습니다.{" "}
                                {jobQuery.data?.error?.message ?? ""}
                            </p>
                        ) : (
                            <LoadingSpinner
                                label={`메타데이터 추출 중... (${jobQuery.data?.progress ?? 0}%)`}
                            />
                        )}
                    </div>
                ) : null}

                <div className={styles.actions}>
                    <button
                        type="submit"
                        className={styles.primaryButton}
                        disabled={!upload.file || isBusy || Boolean(jobId)}
                    >
                        업로드 후 분석 시작
                    </button>
                    {isBusy ? (
                        <button
                            type="button"
                            className={styles.secondaryButton}
                            onClick={handleCancel}
                        >
                            취소
                        </button>
                    ) : null}
                    {jobId ? (
                        <button
                            type="button"
                            className={styles.secondaryButton}
                            onClick={() => navigate("/cases")}
                        >
                            Case 목록으로
                        </button>
                    ) : null}
                </div>
            </form>
        </div>
    );
}

export default UploadPage;
