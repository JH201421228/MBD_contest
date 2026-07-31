import { NavLink, Outlet } from "react-router-dom";

import { useCurrentUser, useLogout } from "@/hooks/useAuth";
import styles from "./MainLayout.module.css";

/**
 * 03_SCREEN_SPEC 공통 영역
 * - Sidebar: Home, Upload, Quality, Segmentation, Interpretation, Results, Evidence, Reports, History
 * - Header: 사용자 정보
 * - 상단 고정 경고 배너
 *
 * 각 단계 화면은 이후 스프린트에서 추가한다. 아직 구현되지 않은 항목은
 * disabled 상태로 두어 사이드바 구조만 먼저 고정한다.
 */
const NAV_ITEMS = [
    { to: "/home", label: "Home", ready: true },
    { to: "/cases", label: "Cases", ready: true },
    { to: "/upload", label: "Upload", ready: true },
    { to: "/quality", label: "Quality", ready: false },
    { to: "/segmentation", label: "Segmentation", ready: false },
    { to: "/interpretation", label: "Interpretation", ready: false },
    { to: "/results", label: "Results", ready: false },
    { to: "/evidence", label: "Evidence", ready: false },
    { to: "/reports", label: "Reports", ready: false },
    { to: "/history", label: "History", ready: false },
];

function MainLayout() {
    const { user } = useCurrentUser();
    const logoutMutation = useLogout();

    return (
        <div className={styles.shell}>
            <div className={styles.disclaimer} role="alert">
                Research prototype only. Not for clinical diagnosis.
            </div>

            <div className={styles.body}>
                <aside className={styles.sidebar}>
                    <div className={styles.brand}>EchoMI Assist</div>
                    <nav className={styles.nav}>
                        {NAV_ITEMS.map((item) =>
                            item.ready ? (
                                <NavLink
                                    key={item.to}
                                    to={item.to}
                                    className={({ isActive }) =>
                                        isActive ? `${styles.navItem} ${styles.navItemActive}` : styles.navItem
                                    }
                                >
                                    {item.label}
                                </NavLink>
                            ) : (
                                <span
                                    key={item.to}
                                    className={`${styles.navItem} ${styles.navItemDisabled}`}
                                    aria-disabled="true"
                                    title="준비 중입니다"
                                >
                                    {item.label}
                                </span>
                            )
                        )}
                    </nav>
                </aside>

                <div className={styles.main}>
                    <header className={styles.header}>
                        <div className={styles.headerSpacer} />
                        <div className={styles.userArea}>
                            {user?.email ? <span className={styles.userEmail}>{user.email}</span> : null}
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
