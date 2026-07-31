import { useNavigate, useParams } from "react-router-dom";

import AreaCurve from "@/components/AreaCurve/AreaCurve";
import LoadingSpinner from "@/components/LoadingSpinner/LoadingSpinner";
import StageNav from "@/components/StageNav/StageNav";
import {
    describeError,
    useCasePipeline,
    useStartSegmentation,
} from "@/hooks/usePipeline";
import styles from "@/styles/stage.module.css";

/** SCR-005 Segmentation + 정량화 */
function SegmentationPage() {
    const { caseId } = useParams();
    const navigate = useNavigate();
    const { data: pipeline, isLoading } = useCasePipeline(caseId);
    const startSeg = useStartSegmentation(caseId);

    if (isLoading) return <LoadingSpinner fullscreen label="불러오는 중입니다..." />;

    const seg = pipeline?.segmentation;
    const isRunning = pipeline?.status === "SEGMENTING";
    const lv = seg?.lv_metrics ?? {};
    const sectors = lv.sectors ?? [];
    const npu = seg?.npu ?? {};

    return (
        <div className={styles.page}>
            <StageNav caseId={caseId} pipeline={pipeline} />

            <header className={styles.header}>
                <div>
                    <h1 className={styles.title}>Segmentation</h1>
                    <p className={styles.subtitle}>
                        NPU 서버에서 좌심실을 분할하고 정량 지표를 계산합니다.
                    </p>
                </div>
                <div className={styles.actions}>
                    <button
                        type="button"
                        className={styles.secondaryButton}
                        onClick={() => startSeg.mutate()}
                        disabled={startSeg.isPending || isRunning}
                    >
                        {seg ? "다시 실행" : "분할 실행"}
                    </button>
                    <button
                        type="button"
                        className={styles.primaryButton}
                        onClick={() => navigate(`/cases/${caseId}/interpretation`)}
                        disabled={!seg || !["SUCCEEDED", "WARNING"].includes(seg.status)}
                    >
                        해석 단계로
                    </button>
                </div>
            </header>

            {startSeg.isError ? (
                <p className={styles.error} role="alert">
                    {describeError(startSeg.error)}
                </p>
            ) : null}

            {isRunning ? (
                <div className={styles.card}>
                    <LoadingSpinner label="NPU 서버 추론 중입니다..." />
                </div>
            ) : null}

            {!seg && !isRunning ? (
                <div className={styles.empty}>
                    아직 분할을 실행하지 않았습니다. 품질 검사를 통과했다면 실행할 수 있습니다.
                </div>
            ) : null}

            {seg?.error ? (
                <p className={styles.error} role="alert">
                    <span className={styles.mono}>{seg.error.code}</span> {seg.error.message}
                </p>
            ) : null}

            {seg && !seg.error ? (
                <>
                    <section className={styles.card}>
                        <h2 className={styles.cardTitle}>분할 품질</h2>
                        <div className={styles.grid}>
                            <div className={styles.metric}>
                                <div className="k">상태</div>
                                <div className="v">{seg.status}</div>
                            </div>
                            <div className={styles.metric}>
                                <div className="k">평균 신뢰도</div>
                                <div className="v">{seg.mean_confidence ?? "-"}</div>
                            </div>
                            <div className={styles.metric}>
                                <div className="k">실패 프레임 비율</div>
                                <div className="v">
                                    {seg.failed_frame_ratio !== null
                                        ? `${(seg.failed_frame_ratio * 100).toFixed(1)}%`
                                        : "-"}
                                </div>
                            </div>
                            <div className={styles.metric}>
                                <div className="k">시간적 일관성</div>
                                <div className="v">{seg.temporal_consistency ?? "-"}</div>
                            </div>
                            <div className={styles.metric}>
                                <div className="k">Fallback</div>
                                <div className="v">{seg.fallback_used ? "사용" : "미사용"}</div>
                            </div>
                        </div>
                    </section>

                    <section className={styles.card}>
                        <h2 className={styles.cardTitle}>LV 정량 지표</h2>
                        <div className={styles.grid}>
                            <div className={styles.metric}>
                                <div className="k">EF-proxy (area-based)</div>
                                <div className="v">
                                    {seg.ef_proxy !== null ? `${seg.ef_proxy}%` : "-"}
                                </div>
                            </div>
                            <div className={styles.metric}>
                                <div className="k">ED frame</div>
                                <div className="v">{seg.ed_frame_index ?? "-"}</div>
                            </div>
                            <div className={styles.metric}>
                                <div className="k">ES frame</div>
                                <div className="v">{seg.es_frame_index ?? "-"}</div>
                            </div>
                            <div className={styles.metric}>
                                <div className="k">심박수 추정</div>
                                <div className="v">
                                    {lv.heart_rate_bpm ? `${lv.heart_rate_bpm} bpm` : "-"}
                                </div>
                            </div>
                            <div className={styles.metric}>
                                <div className="k">Cycle</div>
                                <div className="v">{lv.cycle_count ?? "-"}</div>
                            </div>
                        </div>

                        {seg.phase_detection_failed ? (
                            <p className={styles.notice}>
                                유효한 심장주기를 찾지 못해 key frame을 등간격으로 선정했습니다.
                                EF-proxy와 sector 지표는 제공되지 않습니다.
                            </p>
                        ) : (
                            <AreaCurve
                                values={lv.area_curve ?? []}
                                edIndex={seg.ed_frame_index}
                                esIndex={seg.es_frame_index}
                            />
                        )}
                    </section>

                    {sectors.length > 0 ? (
                        <section className={styles.card}>
                            <h2 className={styles.cardTitle}>분절별 벽운동</h2>
                            <div className={styles.tableWrap}>
                                <table className={styles.table}>
                                    <thead>
                                        <tr>
                                            <th>Sector</th>
                                            <th>Fractional shortening</th>
                                            <th>Hypokinetic 후보</th>
                                        </tr>
                                    </thead>
                                    <tbody>
                                        {sectors.map((sector) => (
                                            <tr key={sector.name}>
                                                <td>{sector.name}</td>
                                                <td>
                                                    {sector.fractional_shortening !== null
                                                        ? sector.fractional_shortening.toFixed(3)
                                                        : "-"}
                                                </td>
                                                <td>
                                                    {sector.hypokinetic_candidate ? (
                                                        <span
                                                            className={`${styles.badge} ${styles.badgeWarning}`}
                                                        >
                                                            후보
                                                        </span>
                                                    ) : (
                                                        "—"
                                                    )}
                                                </td>
                                            </tr>
                                        ))}
                                    </tbody>
                                </table>
                            </div>
                        </section>
                    ) : null}

                    <section className={styles.card}>
                        <h2 className={styles.cardTitle}>
                            Key Frame ({seg.key_frames?.length ?? 0})
                        </h2>
                        <div className={styles.imageGrid}>
                            {seg.overlay_preview_url ? (
                                <figure className={styles.figure}>
                                    <img src={seg.overlay_preview_url} alt="LV overlay 미리보기" />
                                    <figcaption>Overlay 미리보기</figcaption>
                                </figure>
                            ) : null}
                            {(seg.key_frames ?? []).map((frame) => (
                                <figure key={frame.id} className={styles.figure}>
                                    <img
                                        src={frame.overlay_url ?? frame.original_url}
                                        alt={`${frame.role} key frame`}
                                    />
                                    <figcaption>
                                        {frame.role} · frame {frame.frame_index} ·{" "}
                                        <span className={styles.mono}>{frame.id}</span>
                                    </figcaption>
                                </figure>
                            ))}
                        </div>
                    </section>

                    <section className={styles.card}>
                        <h2 className={styles.cardTitle}>NPU 실행 정보</h2>
                        <div className={styles.grid}>
                            <div className={styles.metric}>
                                <div className="k">Endpoint</div>
                                <div className="v">{npu.endpoint_alias ?? "-"}</div>
                            </div>
                            <div className={styles.metric}>
                                <div className="k">Model</div>
                                <div className="v">{npu.remote_model_id ?? "-"}</div>
                            </div>
                            <div className={styles.metric}>
                                <div className="k">Revision</div>
                                <div className="v">{npu.model_revision ?? "-"}</div>
                            </div>
                            <div className={styles.metric}>
                                <div className="k">Batch</div>
                                <div className="v">
                                    {npu.total_batches ?? "-"} (실패 {npu.failed_batches ?? 0} /
                                    재시도 {npu.retried_batches ?? 0})
                                </div>
                            </div>
                            <div className={styles.metric}>
                                <div className="k">추론 시간</div>
                                <div className="v">{npu.inference_time_ms ?? "-"} ms</div>
                            </div>
                        </div>
                    </section>
                </>
            ) : null}
        </div>
    );
}

export default SegmentationPage;
