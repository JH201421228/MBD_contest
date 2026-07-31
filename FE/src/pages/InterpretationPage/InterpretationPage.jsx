import { useNavigate, useParams } from "react-router-dom";

import LoadingSpinner from "@/components/LoadingSpinner/LoadingSpinner";
import StageNav from "@/components/StageNav/StageNav";
import {
    describeError,
    useCasePipeline,
    useStartInterpretation,
} from "@/hooks/usePipeline";
import styles from "@/styles/stage.module.css";

/** SCR-006 Interpretation Progress */
function InterpretationPage() {
    const { caseId } = useParams();
    const navigate = useNavigate();
    const { data: pipeline, isLoading } = useCasePipeline(caseId);
    const startInterp = useStartInterpretation(caseId);

    if (isLoading) return <LoadingSpinner fullscreen label="불러오는 중입니다..." />;

    const interp = pipeline?.interpretation;
    const seg = pipeline?.segmentation;
    const isRunning = pipeline?.status === "INTERPRETING";
    const sentFrames = (seg?.key_frames ?? []).filter((f) => f.masked);

    return (
        <div className={styles.page}>
            <StageNav caseId={caseId} pipeline={pipeline} />

            <header className={styles.header}>
                <div>
                    <h1 className={styles.title}>Interpretation</h1>
                    <p className={styles.subtitle}>
                        key frame과 정량 지표를 외부 VLM API에 보내 위험도와 소견을 받습니다.
                    </p>
                </div>
                <div className={styles.actions}>
                    <button
                        type="button"
                        className={styles.secondaryButton}
                        onClick={() => startInterp.mutate({})}
                        disabled={startInterp.isPending || isRunning}
                    >
                        {interp ? "다시 해석" : "해석 실행"}
                    </button>
                    <button
                        type="button"
                        className={styles.primaryButton}
                        onClick={() => navigate(`/cases/${caseId}/results`)}
                        disabled={!interp || interp.status !== "SUCCEEDED"}
                    >
                        결과 보기
                    </button>
                </div>
            </header>

            {startInterp.isError ? (
                <p className={styles.error} role="alert">
                    {describeError(startInterp.error)}
                </p>
            ) : null}

            <section className={styles.card}>
                <h2 className={styles.cardTitle}>전송 대상</h2>
                <div className={styles.grid}>
                    <div className={styles.metric}>
                        <div className="k">Key frame</div>
                        <div className="v">{sentFrames.length}장</div>
                    </div>
                    <div className={styles.metric}>
                        <div className="k">EF-proxy</div>
                        <div className="v">
                            {seg?.ef_proxy !== null && seg?.ef_proxy !== undefined
                                ? `${seg.ef_proxy}%`
                                : "-"}
                        </div>
                    </div>
                    <div className={styles.metric}>
                        <div className="k">Sector 지표</div>
                        <div className="v">{seg?.lv_metrics?.sectors?.length ?? 0}개</div>
                    </div>
                    <div className={styles.metric}>
                        <div className="k">마스킹 확인</div>
                        <div className="v">
                            {sentFrames.length === (seg?.key_frames?.length ?? 0)
                                ? "완료"
                                : "일부 미적용"}
                        </div>
                    </div>
                </div>
                <p className={styles.notice}>
                    원본 영상 전체는 전송하지 않습니다. 장비 burn-in 텍스트를 마스킹한 key frame과
                    수치 지표만 외부로 나갑니다.
                </p>
            </section>

            {isRunning ? (
                <div className={styles.card}>
                    <LoadingSpinner label="외부 VLM API 호출 중입니다..." />
                    <p className={styles.notice}>
                        보통 10~25초가 걸립니다. 재시도가 발생하면 더 길어질 수 있습니다.
                    </p>
                </div>
            ) : null}

            {interp?.error ? (
                <div className={styles.error} role="alert">
                    <div>
                        <span className={styles.mono}>{interp.error.code}</span>
                    </div>
                    <div>{interp.error.message}</div>
                    <div style={{ marginTop: 8 }}>
                        시도 횟수 {interp.attempt_count}회. 정량 지표까지의 결과는 보존됩니다.
                    </div>
                </div>
            ) : null}

            {interp && interp.status === "SUCCEEDED" ? (
                <section className={styles.card}>
                    <h2 className={styles.cardTitle}>호출 결과</h2>
                    <div className={styles.grid}>
                        <div className={styles.metric}>
                            <div className="k">Provider</div>
                            <div className="v">{interp.provider ?? "-"}</div>
                        </div>
                        <div className={styles.metric}>
                            <div className="k">Model</div>
                            <div className="v">{interp.vlm_model ?? "-"}</div>
                        </div>
                        <div className={styles.metric}>
                            <div className="k">Prompt</div>
                            <div className="v">{interp.prompt_version ?? "-"}</div>
                        </div>
                        <div className={styles.metric}>
                            <div className="k">시도 횟수</div>
                            <div className="v">{interp.attempt_count}</div>
                        </div>
                        <div className={styles.metric}>
                            <div className="k">지연</div>
                            <div className="v">{interp.latency_ms ?? "-"} ms</div>
                        </div>
                        <div className={styles.metric}>
                            <div className="k">토큰</div>
                            <div className="v">
                                {interp.usage?.input_tokens ?? 0} / {interp.usage?.output_tokens ?? 0}
                            </div>
                        </div>
                    </div>

                    {interp.attempt_count > 1 ? (
                        <p className={styles.notice}>
                            첫 응답이 검증을 통과하지 못해 재요청했습니다. 최종 응답은 검증을
                            통과했습니다.
                        </p>
                    ) : null}
                </section>
            ) : null}

            {!interp && !isRunning ? (
                <div className={styles.empty}>
                    아직 해석을 실행하지 않았습니다. 분할이 완료되었다면 실행할 수 있습니다.
                </div>
            ) : null}
        </div>
    );
}

export default InterpretationPage;
