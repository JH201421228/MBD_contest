import { NavLink } from "react-router-dom";

import styles from "./StageNav.module.css";

/**
 * Case 내부 단계 이동 탭.
 * 아직 도달하지 못한 단계는 비활성으로 표시해 순서를 드러낸다.
 */
const STAGES = [
    { slug: "", label: "개요" },
    { slug: "quality", label: "Quality" },
    { slug: "segmentation", label: "Segmentation" },
    { slug: "interpretation", label: "Interpretation" },
    { slug: "results", label: "Results" },
    { slug: "evidence", label: "Evidence" },
    { slug: "report", label: "Report" },
];

function StageNav({ caseId, pipeline }) {
    const reached = {
        "": true,
        quality: true,
        segmentation: Boolean(pipeline?.quality),
        interpretation: Boolean(pipeline?.segmentation),
        results: Boolean(pipeline?.interpretation),
        evidence: Boolean(pipeline?.interpretation),
        report: Boolean(pipeline?.interpretation),
    };

    return (
        <nav className={styles.nav} aria-label="분석 단계">
            {STAGES.map((stage) => {
                const to = stage.slug ? `/cases/${caseId}/${stage.slug}` : `/cases/${caseId}`;
                const isReady = reached[stage.slug];

                if (!isReady) {
                    return (
                        <span
                            key={stage.slug || "overview"}
                            className={`${styles.tab} ${styles.tabDisabled}`}
                            aria-disabled="true"
                            title="이전 단계를 먼저 완료하세요"
                        >
                            {stage.label}
                        </span>
                    );
                }

                return (
                    <NavLink
                        key={stage.slug || "overview"}
                        to={to}
                        end={stage.slug === ""}
                        className={({ isActive }) =>
                            isActive ? `${styles.tab} ${styles.tabActive}` : styles.tab
                        }
                    >
                        {stage.label}
                    </NavLink>
                );
            })}
        </nav>
    );
}

export default StageNav;
