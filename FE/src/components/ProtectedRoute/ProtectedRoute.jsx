import { Navigate, Outlet, useLocation } from "react-router-dom";

import LoadingSpinner from "@/components/LoadingSpinner/LoadingSpinner";
import { useCurrentUser } from "@/hooks/useAuth";
import styles from "./ProtectedRoute.module.css";

/**
 * 로그인이 필요한 라우트를 감싸는 가드
 *
 * - Firebase 인증 상태 확인 중에는 스피너를 보여준다.
 * - 비로그인 상태면 원래 가려던 경로를 기억한 채 /login으로 보낸다.
 */
function ProtectedRoute() {
    const { user, loading } = useCurrentUser();
    const location = useLocation();

    if (loading) {
        return (
            <div className={styles.container}>
                <LoadingSpinner fullscreen label="인증 정보를 확인하는 중입니다..." />
            </div>
        );
    }

    if (!user) {
        return <Navigate to="/login" state={{ from: location }} replace />;
    }

    return <Outlet />;
}

export default ProtectedRoute;
