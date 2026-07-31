import { Link } from "react-router-dom";

import LoadingSpinner from "@/components/LoadingSpinner/LoadingSpinner";
import { useCaseList, useDeleteCase } from "@/hooks/useCases";
import { formatDateTime } from "@/utils/format";
import styles from "./CaseListPage.module.css";

function CaseListPage() {
    const { data, isLoading, isError, error } = useCaseList({ page: 1, size: 20 });
    const deleteMutation = useDeleteCase();

    if (isLoading) {
        return <LoadingSpinner fullscreen label="Case 목록을 불러오는 중입니다..." />;
    }

    if (isError) {
        return (
            <p className={styles.error} role="alert">
                목록을 불러오지 못했습니다. {error?.message}
            </p>
        );
    }

    const items = data?.items ?? [];

    return (
        <div className={styles.page}>
            <header className={styles.header}>
                <div>
                    <h1 className={styles.title}>Cases</h1>
                    <p className={styles.subtitle}>총 {data?.meta?.total ?? 0}건</p>
                </div>
                <Link to="/upload" className={styles.primaryLink}>
                    새 분석 시작
                </Link>
            </header>

            {items.length === 0 ? (
                <div className={styles.empty}>
                    <p>아직 생성된 Case가 없습니다.</p>
                    <Link to="/upload" className={styles.primaryLink}>
                        첫 영상 업로드하기
                    </Link>
                </div>
            ) : (
                <div className={styles.tableWrap}>
                    <table className={styles.table}>
                        <thead>
                            <tr>
                                <th>제목</th>
                                <th>View</th>
                                <th>상태</th>
                                <th>생성일</th>
                                <th aria-label="작업" />
                            </tr>
                        </thead>
                        <tbody>
                            {items.map((item) => (
                                <tr key={item.id}>
                                    <td>
                                        <Link to={`/cases/${item.id}`} className={styles.rowLink}>
                                            {item.title}
                                        </Link>
                                    </td>
                                    <td>{item.view_type}</td>
                                    <td>
                                        <span className={styles.status}>{item.status}</span>
                                    </td>
                                    <td>{formatDateTime(item.created_at)}</td>
                                    <td className={styles.rowActions}>
                                        <button
                                            type="button"
                                            className={styles.deleteButton}
                                            onClick={() => deleteMutation.mutate(item.id)}
                                            disabled={deleteMutation.isPending}
                                        >
                                            삭제
                                        </button>
                                    </td>
                                </tr>
                            ))}
                        </tbody>
                    </table>
                </div>
            )}
        </div>
    );
}

export default CaseListPage;
