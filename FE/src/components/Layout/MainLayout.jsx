import { NavLink, Outlet, useMatch } from "react-router-dom";

import { useCurrentUser, useLogout } from "@/hooks/useAuth";
import styles from "./MainLayout.module.css";

/**
 * 03_SCREEN_SPEC 공통 영역
 * - Sidebar: Home, Cases, Upload, 단계별 화면, History
 * - Header: 사용자 정보
 * - 상단 고정 경고 배너
 *
 * 단계 화면은 Case에 종속되므로, 현재 보고 있는 Case가 있을 때만 활성화된다.
 */
const GLOBAL_ITEMS = [
    { to: "/home", label: "Home" },
    { to: "/cases", label: "Cases" },
    { to: "/upload", label: "Upload" },
    { to: "/history", label: "History" },
];

const STAGE_ITEMS = [
    { slug: "quality", label: "Quality" },
    { slug: "segmentation", label: "Segmentation" },
    { slug: "interpretation", label: "Interpretation" },
    { slug: "results", label: "Results" },
    { slug: "evidence", label: "Evidence" },
    { slug: "report", label: "Report" },
];

function MainLayout() {
    const { user } = useCurrentUser();
    const logoutMutation = useLogout();

    // 현재 URL에서 Case를 읽어 단계 메뉴를 활성화한다.
    // 두 훅 모두 무조건 호출해야 호출 순서가 매 렌더 동일하다.
    const stageMatch = useMatch("/cases/:caseId/*");
    const detailMatch = useMatch("/cases/:caseId");
    const caseId = stageMatch?.params?.caseId ?? detailMatch?.params?.caseId;

    const navClass = ({ isActive }) =>
        isActive ? `${styles.navItem} ${styles.navItemActive}` : styles.navItem;

    return (
        <div className={styles.shell}>
            <div className={styles.disclaimer} role="alert">
                Research prototype only. Not for clinical diagnosis.
            </div>

            <div className={styles.body}>
                <aside className={styles.sidebar}>
                    <div className={styles.brand}>EchoMI Assist</div>

                    <nav className={styles.nav}>
                        {GLOBAL_ITEMS.map((item) => (
                            <NavLink key={item.to} to={item.to} className={navClass}>
                                {item.label}
                            </NavLink>
                        ))}
                    </nav>

                    <div className={styles.navSection}>
                        <div className={styles.navSectionTitle}>분석 단계</div>
                        <nav className={styles.nav}>
                            {STAGE_ITEMS.map((item) =>
                                caseId ? (
                                    <NavLink
                                        key={item.slug}
                                        to={`/cases/${caseId}/${item.slug}`}
                                        className={navClass}
                                    >
                                        {item.label}
                                    </NavLink>
                                ) : (
                                    <span
                                        key={item.slug}
                                        className={`${styles.navItem} ${styles.navItemDisabled}`}
                                        aria-disabled="true"
                                        title="Case를 먼저 선택하세요"
                                    >
                                        {item.label}
                                    </span>
                                )
                            )}
                        </nav>
                        {!caseId ? (
                            <p className={styles.navHint}>Case를 선택하면 활성화됩니다.</p>
                        ) : null}
                    </div>
                </aside>

                <div className={styles.main}>
                    <header className={styles.header}>
                        <div className={styles.headerSpacer} />
                        <div className={styles.userArea}>
                            {user?.email ? (
                                <span className={styles.userEmail}>{user.email}</span>
                            ) : null}
                            <button
                                type="button"
                                className={styles.logoutButton}
                                onClick={() => logoutMutation.mutate()}
                                disabled={logoutMutation.isPending}
                            >
                                로그아웃
                            </button>
                        </div>
                    </header>

                    <main className={styles.content}>
                        <Outlet />
                    </main>
                </div>
            </div>
        </div>
    );
}

export default MainLayout;
