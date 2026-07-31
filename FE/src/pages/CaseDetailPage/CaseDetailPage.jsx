import { Link, useParams } from "react-router-dom";

import LoadingSpinner from "@/components/LoadingSpinner/LoadingSpinner";
import StageNav from "@/components/StageNav/StageNav";
import { useCase } from "@/hooks/useCases";
import { useCasePipeline } from "@/hooks/usePipeline";
import {
    formatBytes,
    formatDateTime,
    formatDuration,
    formatFps,
    formatResolution,
} from "@/utils/format";
import styles from "./CaseDetailPage.module.css";

function CaseDetailPage() {
    const { caseId } = useParams();
    const { data, isLoading, isError, error } = useCase(caseId);
    const { data: pipeline } = useCasePipeline(caseId);

    if (isLoading) {
        return <LoadingSpinner fullscreen label="Case를 불러오는 중입니다..." />;
    }

    if (isError) {
        return (
            <p className={styles.error} role="alert">
                Case를 불러오지 못했습니다. {error?.response?.data?.error?.message ?? error?.message}
            </p>
        );
    }

    const video = data.videos?.[0];

    return (
        <div className={styles.page}>
            <StageNav caseId={caseId} pipeline={pipeline} />

            <header className={styles.header}>
                <h1 className={styles.title}>{data.title}</h1>
                <span className={styles.status}>{data.status}</span>
                <Link to={`/cases/${caseId}/quality`} className={styles.nextLink}>
                    다음 단계 →
                </Link>
            </header>

            <section className={styles.card}>
                <h2 className={styles.sectionTitle}>Case</h2>
                <dl className={styles.definitions}>
                    <div>
                        <dt>ID</dt>
                        <dd className={styles.mono}>{data.id}</dd>
                    </div>
                    <div>
                        <dt>View</dt>
                        <dd>{data.view_type}</dd>
                    </div>
                    <div>
                        <dt>생성일</dt>
                        <dd>{formatDateTime(data.created_at)}</dd>
                    </div>
                    <div>
                        <dt>Revision</dt>
                        <dd>{data.current_revision}</dd>
                    </div>
                </dl>
                {data.notes ? <p className={styles.notes}>{data.notes}</p> : null}
            </section>

            <section className={styles.card}>
                <h2 className={styles.sectionTitle}>Video</h2>
                {video ? (
                    <dl className={styles.definitions}>
                        <div>
                            <dt>파일명</dt>
                            <dd>{video.original_filename}</dd>
                        </div>
                        <div>
                            <dt>크기</dt>
                            <dd>{formatBytes(video.size_bytes)}</dd>
                        </div>
                        <div>
                            <dt>상태</dt>
                            <dd>{video.upload_status}</dd>
                        </div>
                        <div>
                            <dt>코덱</dt>
                            <dd>{video.codec ?? "-"}</dd>
                        </div>
                        <div>
                            <dt>길이</dt>
                            <dd>{formatDuration(video.duration_ms)}</dd>
                        </div>
                        <div>
                            <dt>FPS</dt>
                            <dd>{formatFps(video.fps)}</dd>
                        </div>
                        <div>
                            <dt>해상도</dt>
                            <dd>{formatResolution(video.width, video.height)}</dd>
                        </div>
                        <div>
                            <dt>프레임 수</dt>
                            <dd>{video.frame_count ?? "-"}</dd>
                        </div>
                    </dl>
                ) : (
                    <p className={styles.placeholder}>업로드된 영상이 없습니다.</p>
                )}
            </section>

            <p className={styles.placeholder}>
                품질 검사 이후 단계는 순차적으로 연결됩니다.
            </p>
        </div>
    );
}

export default CaseDetailPage;
