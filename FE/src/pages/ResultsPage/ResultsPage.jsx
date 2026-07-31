import { Link, useParams } from "react-router-dom";

import LoadingSpinner from "@/components/LoadingSpinner/LoadingSpinner";
import StageNav from "@/components/StageNav/StageNav";
import { useCasePipeline } from "@/hooks/usePipeline";
import styles from "@/styles/stage.module.css";

const RISK_BADGE = {
    LOW: styles.badgeLow,
    INTERMEDIATE: styles.badgeIntermediate,
    HIGH: styles.badgeHigh,
};

const RISK_LABEL = { LOW: "낮음", INTERMEDIATE: "중간", HIGH: "높음" };
const SEVERITY_LABEL = { NORMAL: "정상", BORDERLINE: "경계", ABNORMAL: "이상" };

/** SCR-007 Results */
function ResultsPage() {
    const { caseId } = useParams();
    const { data: pipeline, isLoading } = useCasePipeline(caseId);

    if (isLoading) return <LoadingSpinner fullscreen label="불러오는 중입니다..." />;

    const interp = pipeline?.interpretation;
    const seg = pipeline?.segmentation;
    const quality = pipeline?.quality;

    if (!interp || interp.status !== "SUCCEEDED") {
        return (
            <div className={styles.page}>
                <StageNav caseId={caseId} pipeline={pipeline} />
                <div className={styles.empty}>
                    아직 해석 결과가 없습니다.{" "}
                    <Link to={`/cases/${caseId}/interpretation`}>해석 단계</Link>에서 실행하세요.
                </div>
            </div>
        );
    }

    const withheld = interp.insufficient_evidence;

    return (
        <div className={styles.page}>
            <StageNav caseId={caseId} pipeline={pipeline} />

            <header className={styles.header}>
                <div>
                    <h1 className={styles.title}>Results</h1>
                    <p className={styles.subtitle}>
                        MI-associated pattern에 대한 모델 예측 결과입니다.
                    </p>
                </div>
                <div className={styles.actions}>
                    <Link to={`/cases/${caseId}/evidence`} className={styles.secondaryButton}>
                        근거 보기
                    </Link>
                    <Link to={`/cases/${caseId}/report`} className={styles.primaryButton}>
                        리포트
                    </Link>
                </div>
            </header>

            <section className={styles.card}>
                <div className={styles.grid}>
                    <div className={styles.metric}>
                        <div className="k">Risk Level</div>
                        <div className="v">
                            {withheld ? (
                                <span className={`${styles.badge} ${styles.badgeNeutral}`}>
                                    판단 보류
                                </span>
                            ) : (
                                <span
                                    className={`${styles.badge} ${
                                        RISK_BADGE[interp.risk_level] ?? styles.badgeNeutral
                                    }`}
                                >
                                    {RISK_LABEL[interp.risk_level] ?? interp.risk_level}
                                </span>
                            )}
                        </div>
                    </div>
                    <div className={styles.metric}>
                        <div className="k">VLM Confidence</div>
                        <div className="v">{interp.confidence ?? "-"}</div>
                    </div>
                    <div className={styles.metric}>
                        <div className="k">EF-proxy (area-based)</div>
                        <div className="v">
                            {seg?.ef_proxy !== null && seg?.ef_proxy !== undefined
                                ? `${seg.ef_proxy}%`
                                : "-"}
                        </div>
                    </div>
                    <div className={styles.metric}>
                        <div className="k">Quality</div>
                        <div className="v">
                            {quality?.decision ?? "-"} ({quality?.overall_score ?? "-"})
                        </div>
                    </div>
                    <div className={styles.metric}>
                        <div className="k">Segmentation</div>
                        <div className="v">{seg?.npu?.remote_model_id ?? "-"}</div>
                    </div>
                    <div className={styles.metric}>
                        <div className="k">VLM</div>
                        <div className="v">
                            {interp.vlm_model ?? "-"} / {interp.prompt_version ?? "-"}
                        </div>
                    </div>
                </div>

                {withheld ? (
                    <p className={styles.notice}>
                        제공된 지표와 key frame만으로는 위험도를 판단할 근거가 부족하다고
                        회신했습니다. 위험도 등급은 제공되지 않습니다.
                    </p>
                ) : null}

                {interp.metric_mismatch ? (
                    <p className={styles.notice}>
                        위험도 판단이 정량 지표와 어긋나는 부분이 있습니다. 근거 화면에서
                        지표와 함께 확인하세요.
                    </p>
                ) : null}
            </section>

            <section className={styles.card}>
                <h2 className={styles.cardTitle}>
                    소견 <span className={styles.aiTag}>AI-generated</span>
                </h2>
                <div className={styles.aiBlock}>{interp.summary}</div>
            </section>

            <section className={styles.card}>
                <h2 className={styles.cardTitle}>
                    세부 소견 <span className={styles.aiTag}>AI-generated</span>
                </h2>
                <div className={styles.tableWrap}>
                    <table className={styles.table}>
                        <thead>
                            <tr>
                                <th>부위</th>
                                <th>관찰</th>
                                <th>정도</th>
                            </tr>
                        </thead>
                        <tbody>
                            {(interp.findings ?? []).map((finding, index) => (
                                <tr key={`${finding.region}-${index}`}>
                                    <td>{finding.region}</td>
                                    <td>{finding.observation}</td>
                                    <td>
                                        {SEVERITY_LABEL[finding.severity] ?? finding.severity}
                                    </td>
                                </tr>
                            ))}
                        </tbody>
                    </table>
                </div>
            </section>

            <section className={styles.card}>
                <h2 className={styles.cardTitle}>Key Frame</h2>
                <div className={styles.imageGrid}>
                    {(interp.key_frames ?? []).map((frame) => (
                        <figure key={frame.id} className={styles.figure}>
                            <img
                                src={frame.overlay_url ?? frame.original_url}
                                alt={`${frame.role} key frame`}
                            />
                            <figcaption>
                                {frame.role} · frame {frame.frame_index}
                            </figcaption>
                        </figure>
                    ))}
                </div>
            </section>

            <p className={styles.notice}>
                본 소견은 외부 VLM이 생성한 서술이며, 병변 위치나 진단을 확정하지 않습니다.
            </p>
        </div>
    );
}

export default ResultsPage;
