import { useNavigate, useParams } from "react-router-dom";

import LoadingSpinner from "@/components/LoadingSpinner/LoadingSpinner";
import StageNav from "@/components/StageNav/StageNav";
import { describeError, useCasePipeline, useStartQualityCheck } from "@/hooks/usePipeline";
import styles from "@/styles/stage.module.css";

const DECISION_BADGE = {
    PASS: styles.badgePass,
    WARNING: styles.badgeWarning,
    FAIL: styles.badgeFail,
};

const METRIC_ROWS = [
    { key: "frame_count", label: "프레임 수" },
    { key: "fps", label: "FPS" },
    { key: "brightness_score", label: "밝기", suffix: "/100" },
    { key: "contrast_score", label: "대비", suffix: "/100" },
    { key: "blur_score", label: "선명도", suffix: "/100" },
    { key: "motion_coverage_score", label: "운동 범위", suffix: "/100" },
];

/** SCR-004 Quality Check */
function QualityPage() {
    const { caseId } = useParams();
    const navigate = useNavigate();
    const { data: pipeline, isLoading } = useCasePipeline(caseId);
    const startCheck = useStartQualityCheck(caseId);

    if (isLoading) return <LoadingSpinner fullscreen label="불러오는 중입니다..." />;

    const quality = pipeline?.quality;
    const isRunning = pipeline?.status === "QUALITY_CHECKING";
    const metrics = quality?.metrics ?? {};
    const warnings = quality?.warnings ?? [];
    const decision = quality?.decision;

    return (
        <div className={styles.page}>
            <StageNav caseId={caseId} pipeline={pipeline} />

            <header className={styles.header}>
                <div>
                    <h1 className={styles.title}>Quality Check</h1>
                    <p className={styles.subtitle}>
                        분석을 진행하기 전에 영상이 조건을 만족하는지 확인합니다.
                    </p>
                </div>
                <div className={styles.actions}>
                    <button
                        type="button"
                        className={styles.secondaryButton}
                        onClick={() => startCheck.mutate()}
                        disabled={startCheck.isPending || isRunning}
                    >
                        {quality ? "다시 검사" : "품질 검사 실행"}
                    </button>
                    <button
                        type="button"
                        className={styles.primaryButton}
                        onClick={() => navigate(`/cases/${caseId}/segmentation`)}
                        disabled={!quality || decision === "FAIL"}
                    >
                        분할 단계로
                    </button>
                </div>
            </header>

            {startCheck.isError ? (
                <p className={styles.error} role="alert">
                    {describeError(startCheck.error)}
                </p>
            ) : null}

            {isRunning ? (
                <div className={styles.card}>
                    <LoadingSpinner label="품질 검사 중입니다..." />
                </div>
            ) : null}

            {!quality && !isRunning ? (
                <div className={styles.empty}>
                    아직 품질 검사를 실행하지 않았습니다. 위 버튼으로 시작하세요.
                </div>
            ) : null}

            {quality ? (
                <>
                    <section className={styles.card}>
                        <h2 className={styles.cardTitle}>판정</h2>
                        <div className={styles.grid}>
                            <div className={styles.metric}>
                                <div className="k">종합 점수</div>
                                <div className="v">{quality.overall_score ?? "-"} / 100</div>
                            </div>
                            <div className={styles.metric}>
                                <div className="k">결과</div>
                                <div className="v">
                                    <span
                                        className={`${styles.badge} ${
                                            DECISION_BADGE[decision] ?? styles.badgeNeutral
                                        }`}
                                    >
                                        {decision ?? "-"}
                                    </span>
                                </div>
                            </div>
                            <div className={styles.metric}>
                                <div className="k">해상도</div>
                                <div className="v">
                                    {metrics.width ?? "-"} × {metrics.height ?? "-"}
                                </div>
                            </div>
                            <div className={styles.metric}>
                                <div className="k">View 신뢰도</div>
                                <div className="v">{metrics.view_confidence ?? "-"}</div>
                            </div>
                        </div>

                        {decision === "FAIL" ? (
                            <p className={styles.error}>
                                품질 기준을 만족하지 못해 이후 단계를 진행할 수 없습니다.
                                다른 영상으로 다시 시도해 주세요.
                            </p>
                        ) : null}
                    </section>

                    <section className={styles.card}>
                        <h2 className={styles.cardTitle}>세부 지표</h2>
                        <div className={styles.grid}>
                            {METRIC_ROWS.map((row) => (
                                <div key={row.key} className={styles.metric}>
                                    <div className="k">{row.label}</div>
                                    <div className="v">
                                        {metrics[row.key] ?? "-"}
                                        {row.suffix && metrics[row.key] !== undefined
                                            ? row.suffix
                                            : ""}
                                    </div>
                                </div>
                            ))}
                        </div>
                    </section>

                    <section className={styles.card}>
                        <h2 className={styles.cardTitle}>경고 ({warnings.length})</h2>
                        {warnings.length === 0 ? (
                            <p className={styles.notice}>경고 없이 통과했습니다.</p>
                        ) : (
                            warnings.map((warning) => (
                                <div key={warning.code} className={styles.warningRow}>
                                    <span
                                        className={`${styles.badge} ${
                                            warning.severity === "FATAL"
                                                ? styles.badgeFail
                                                : styles.badgeWarning
                                        }`}
                                    >
                                        {warning.severity}
                                    </span>
                                    <div>
                                        <div className={styles.mono}>{warning.code}</div>
                                        <div>{warning.message}</div>
                                    </div>
                                </div>
                            ))
                        )}
                    </section>
                </>
            ) : null}
        </div>
    );
}

export default QualityPage;
