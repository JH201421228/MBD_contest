import { useEffect } from "react";
import { useLocation, useNavigate } from "react-router-dom";

import LoadingSpinner from "@/components/LoadingSpinner/LoadingSpinner";
import { useCurrentUser, useGoogleLogin } from "@/hooks/useAuth";
import { IS_DEV_AUTH } from "@/utils/getEnv";
import styles from "./LoginPage.module.css";

/**
 * SCR-001 Login
 *
 * MVP는 Firebase Google 로그인만 지원한다.
 * 로그인 성공 시 FE가 받은 ID Token을 백엔드가 검증한다.
 */
function LoginPage() {
    const { user, loading } = useCurrentUser();
    const loginMutation = useGoogleLogin();
    const navigate = useNavigate();
    const location = useLocation();

    const redirectTo = location.state?.from?.pathname ?? "/home";

    useEffect(() => {
        if (!loading && user) {
            navigate(redirectTo, { replace: true });
        }
    }, [loading, user, navigate, redirectTo]);

    if (loading) {
        return (
            <div className={styles.page}>
                <LoadingSpinner fullscreen label="인증 정보를 확인하는 중입니다..." />
            </div>
        );
    }

    return (
        <div className={styles.page}>
            <div className={styles.card}>
                <h1 className={styles.title}>EchoMI Assist</h1>
                <p className={styles.subtitle}>A4C 심장초음파 분석 연구용 프로토타입</p>

                {IS_DEV_AUTH ? (
                    <p className={styles.devBadge}>
                        로컬 개발 모드 · Firebase 없이 목 계정으로 로그인합니다
                    </p>
                ) : null}

                <button
                    type="button"
                    className={styles.loginButton}
                    onClick={() => loginMutation.mutate()}
                    disabled={loginMutation.isPending}
                >
                    {loginMutation.isPending
                        ? "로그인 중..."
                        : IS_DEV_AUTH
                          ? "로컬 계정으로 로그인"
                          : "Google 계정으로 로그인"}
                </button>

                {loginMutation.isError ? (
                    <p className={styles.error} role="alert">
                        로그인에 실패했습니다. 잠시 후 다시 시도해 주세요.
                    </p>
                ) : null}

                <p className={styles.disclaimer}>
                    본 서비스는 연구용 프로토타입이며 임상 진단 또는 치료 결정에 사용할 수 없습니다.
                </p>
            </div>
        </div>
    );
}

export default LoginPage;
