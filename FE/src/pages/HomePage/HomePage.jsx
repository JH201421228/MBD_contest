import { Link } from "react-router-dom";

import styles from "./HomePage.module.css";

/**
 * SCR-002 Home (골격)
 *
 * 실제 카드(최근 Case, 통계, Demo Case)는 Case API 연동 스프린트에서 채운다.
 * 지금은 파이프라인 단계 구조만 노출한다.
 */
const WORKFLOW_STEPS = [
    { step: 1, title: "Upload", description: "A4C cine video 업로드" },
    { step: 2, title: "Quality", description: "자동 품질 검사 및 분석 gate" },
    { step: 3, title: "Segmentation", description: "2D CNN LV 분할 및 정량 지표" },
    { step: 4, title: "Interpretation", description: "외부 VLM 해석 (risk / 소견 / 근거)" },
    { step: 5, title: "Report", description: "PDF / HTML 리포트 생성" },
];

function HomePage() {
    return (
        <div className={styles.page}>
            <header className={styles.header}>
                <h1 className={styles.title}>Home</h1>
                <p className={styles.subtitle}>
                    A4C 심장초음파 cine video를 업로드하면 품질 검사부터 리포트까지 자동으로 진행됩니다.
                </p>
                <div className={styles.headerActions}>
                    <Link to="/upload" className={styles.primaryLink}>
                        새 분석 시작
                    </Link>
                    <Link to="/cases" className={styles.secondaryLink}>
                        Case 목록
                    </Link>
                </div>
            </header>

            <section className={styles.section}>
                <h2 className={styles.sectionTitle}>분석 파이프라인</h2>
                <ol className={styles.steps}>
                    {WORKFLOW_STEPS.map((item) => (
                        <li key={item.step} className={styles.stepCard}>
                            <span className={styles.stepBadge}>{item.step}</span>
                            <div>
                                <p className={styles.stepTitle}>{item.title}</p>
                                <p className={styles.stepDescription}>{item.description}</p>
                            </div>
                        </li>
                    ))}
                </ol>
            </section>

            <p className={styles.note}>
                각 단계 화면은 순차적으로 연결됩니다. 현재는 인증과 앱 셸까지 구성되어 있습니다.
            </p>
        </div>
    );
}

export default HomePage;
