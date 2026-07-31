import { useState } from "react";
import { Link, useParams } from "react-router-dom";

import LoadingSpinner from "@/components/LoadingSpinner/LoadingSpinner";
import StageNav from "@/components/StageNav/StageNav";
import { useCasePipeline } from "@/hooks/usePipeline";
import styles from "@/styles/stage.module.css";

/**
 * SCR-008 Evidence
 *
 * Grad-CAM 대신 VLM이 제시한 근거를 지표·key frame과 연결해 보여준다.
 * 근거를 클릭하면 참조 대상이 하이라이트된다.
 */
function EvidencePage() {
    const { caseId } = useParams();
    const { data: pipeline, isLoading } = useCasePipeline(caseId);
    const [activeRef, setActiveRef] = useState(null);

    if (isLoading) return <LoadingSpinner fullscreen label="불러오는 중입니다..." />;

    const interp = pipeline?.interpretation;
    const seg = pipeline?.segmentation;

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

    const evidence = interp.evidence ?? [];
    const sectors = seg?.lv_metrics?.sectors ?? [];
    const keyFrames = interp.key_frames ?? [];

    const highlight = (reference) =>
        activeRef === reference ? { outline: "2px solid var(--primary)" } : undefined;

    return (
        <div className={styles.page}>
            <StageNav caseId={caseId} pipeline={pipeline} />

            <header className={styles.header}>
                <div>
                    <h1 className={styles.title}>Evidence</h1>
                    <p className={styles.subtitle}>
                        각 근거가 어떤 지표 또는 key frame을 참조하는지 확인할 수 있습니다.
                    </p>
                </div>
            </header>

            <section className={styles.card}>
                <h2 className={styles.cardTitle}>
                    근거 ({evidence.length}) <span className={styles.aiTag}>AI-generated</span>
                </h2>
                <div className={styles.tableWrap}>
                    <table className={styles.table}>
                        <thead>
                            <tr>
                                <th>주장</th>
                                <th>출처</th>
                                <th>참조</th>
                            </tr>
                        </thead>
                        <tbody>
                            {evidence.map((item, index) => (
                                <tr
                                    key={`${item.reference}-${index}`}
                                    onMouseEnter={() => setActiveRef(item.reference)}
                                    onMouseLeave={() => setActiveRef(null)}
                                    onFocus={() => setActiveRef(item.reference)}
                                    onBlur={() => setActiveRef(null)}
                                    tabIndex={0}
                                    style={
                                        activeRef === item.reference
                                            ? { backgroundColor: "var(--primary-subtle)" }
                                            : undefined
                                    }
                                >
                                    <td>{item.claim}</td>
                                    <td>{item.source === "METRIC" ? "지표" : "Key frame"}</td>
                                    <td>
                                        <span className={styles.mono}>{item.reference}</span>
                                    </td>
                                </tr>
                            ))}
                        </tbody>
                    </table>
                </div>
                <p className={styles.notice}>
                    모든 근거는 실제로 전송된 지표 key 또는 key frame id를 가리키도록 서버에서
                    검증됩니다. 검증에 실패한 응답은 저장되지 않습니다.
                </p>
            </section>

            <section className={styles.card}>
                <h2 className={styles.cardTitle}>참조된 Key Frame</h2>
                <div className={styles.imageGrid}>
                    {keyFrames.map((frame) => (
                        <figure
                            key={frame.id}
                            className={styles.figure}
                            style={highlight(frame.id)}
                        >
                            <img
                                src={frame.overlay_url ?? frame.original_url}
                                alt={`${frame.role} key frame`}
                            />
                            <figcaption>
                                <span className={styles.mono}>{frame.id}</span> · {frame.role} ·
                                frame {frame.frame_index}
                                {frame.sent_to_vlm ? " · 전송됨" : ""}
                            </figcaption>
                        </figure>
                    ))}
                </div>
            </section>

            <section className={styles.card}>
                <h2 className={styles.cardTitle}>참조된 정량 지표</h2>
                <div className={styles.tableWrap}>
                    <table className={styles.table}>
                        <thead>
                            <tr>
                                <th>지표 key</th>
                                <th>값</th>
                            </tr>
                        </thead>
                        <tbody>
                            <tr style={highlight("ef_proxy")}>
                                <td>
                                    <span className={styles.mono}>ef_proxy</span>
                                </td>
                                <td>{seg?.ef_proxy ?? "-"}</td>
                            </tr>
                            {sectors.map((sector) => {
                                const key = `sectors.${sector.name}.fractional_shortening`;
                                return (
                                    <tr key={key} style={highlight(key)}>
                                        <td>
                                            <span className={styles.mono}>{key}</span>
                                        </td>
                                        <td>
                                            {sector.fractional_shortening !== null
                                                ? sector.fractional_shortening.toFixed(3)
                                                : "-"}
                                            {sector.hypokinetic_candidate ? " (hypokinetic 후보)" : ""}
                                        </td>
                                    </tr>
                                );
                            })}
                        </tbody>
                    </table>
                </div>
            </section>

            <section className={styles.card}>
                <h2 className={styles.cardTitle}>한계</h2>
                <ul>
                    {(interp.limitations ?? []).map((item, index) => (
                        <li key={index} style={{ fontSize: 13, color: "var(--text-muted)" }}>
                            {item}
                        </li>
                    ))}
                </ul>
            </section>

            <p className={styles.notice}>
                본 소견은 외부 VLM이 생성한 서술이며, 병변 위치나 진단을 확정하지 않습니다.
            </p>
        </div>
    );
}

export default EvidencePage;
