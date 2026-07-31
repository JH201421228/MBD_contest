import { Link, useParams } from "react-router-dom";

import LoadingSpinner from "@/components/LoadingSpinner/LoadingSpinner";
import StageNav from "@/components/StageNav/StageNav";
import { describeError, useCasePipeline, useStartReport } from "@/hooks/usePipeline";
import { formatDateTime } from "@/utils/format";
import styles from "@/styles/stage.module.css";

/** SCR-009 Report */
function ReportPage() {
    const { caseId } = useParams();
    const { data: pipeline, isLoading } = useCasePipeline(caseId);
    const startReport = useStartReport(caseId);

    if (isLoading) return <LoadingSpinner fullscreen label="불러오는 중입니다..." />;

    const report = pipeline?.report;
    const interp = pipeline?.interpretation;
    const isRunning = pipeline?.status === "REPORTING";
    const canGenerate = interp?.status === "SUCCEEDED";

    return (
        <div className={styles.page}>
            <StageNav caseId={caseId} pipeline={pipeline} />

            <header className={styles.header}>
                <div>
                    <h1 className={styles.title}>Report</h1>
                    <p className={styles.subtitle}>
                        저장된 해석 결과를 렌더링합니다. VLM을 다시 호출하지 않습니다.
                    </p>
                </div>
                <div className={styles.actions}>
                    <button
                        type="button"
                        className={styles.secondaryButton}
                        onClick={() => startReport.mutate({ format: "HTML" })}
                        disabled={!canGenerate || startReport.isPending || isRunning}
                    >
                        {report ? "다시 생성" : "리포트 생성"}
                    </button>
                    {report?.download_url ? (
                        <a
                            href={report.download_url}
                            target="_blank"
                            rel="noreferrer"
                            className={styles.primaryButton}
                        >
                            새 탭에서 열기
                        </a>
                    ) : null}
                </div>
            </header>

            {startReport.isError ? (
                <p className={styles.error} role="alert">
                    {describeError(startReport.error)}
                </p>
            ) : null}

            {!canGenerate ? (
                <div className={styles.empty}>
                    해석이 완료되어야 리포트를 생성할 수 있습니다.{" "}
                    <Link to={`/cases/${caseId}/interpretation`}>해석 단계</Link>로 이동하세요.
                </div>
            ) : null}

            {isRunning ? (
                <div className={styles.card}>
                    <LoadingSpinner label="리포트를 생성하는 중입니다..." />
                </div>
            ) : null}

            {report ? (
                <>
                    <section className={styles.card}>
                        <h2 className={styles.cardTitle}>리포트 정보</h2>
                        <div className={styles.grid}>
                            <div className={styles.metric}>
                                <div className="k">상태</div>
                                <div className="v">{report.status}</div>
                            </div>
                            <div className={styles.metric}>
                                <div className="k">형식</div>
                                <div className="v">{report.format}</div>
                            </div>
                            <div className={styles.metric}>
                                <div className="k">언어</div>
                                <div className="v">{report.language}</div>
                            </div>
                            <div className={styles.metric}>
                                <div className="k">생성 시각</div>
                                <div className="v">{formatDateTime(report.generated_at)}</div>
                            </div>
                        </div>

                        {report.format === "HTML" ? (
                            <p className={styles.notice}>
                                PDF 렌더러(weasyprint)가 설치되어 있지 않으면 HTML로 생성됩니다.
                                시스템 라이브러리 의존이 커서 기본 설치에 포함하지 않았습니다.
                            </p>
                        ) : null}
                    </section>

                    {report.download_url ? (
                        <section className={styles.card}>
                            <h2 className={styles.cardTitle}>미리보기</h2>
                            <iframe
                                title="리포트 미리보기"
                                src={report.download_url}
                                style={{
                                    width: "100%",
                                    height: "720px",
                                    border: "1px solid var(--border)",
                                    borderRadius: "var(--radius-md)",
                                    background: "#fff",
                                }}
                            />
                        </section>
                    ) : null}
                </>
            ) : null}

            {canGenerate && !report && !isRunning ? (
                <div className={styles.empty}>
                    아직 리포트를 생성하지 않았습니다. 위 버튼으로 생성하세요.
                </div>
            ) : null}
        </div>
    );
}

export default ReportPage;
