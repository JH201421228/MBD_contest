import { useMemo, useState } from "react";
import { Link } from "react-router-dom";

import LoadingSpinner from "@/components/LoadingSpinner/LoadingSpinner";
import { CaseStatus, ViewType } from "@/constants/enums";
import { useCaseList } from "@/hooks/useCases";
import { formatDateTime } from "@/utils/format";
import styles from "@/styles/stage.module.css";

const STATUS_OPTIONS = Object.values(CaseStatus);

/** SCR-010 History */
function HistoryPage() {
    const [statusFilter, setStatusFilter] = useState("");
    const [viewFilter, setViewFilter] = useState("");
    const [keyword, setKeyword] = useState("");

    const { data, isLoading, isError, error } = useCaseList({ page: 1, size: 100 });

    const items = useMemo(() => {
        const all = data?.items ?? [];
        return all.filter((item) => {
            if (statusFilter && item.status !== statusFilter) return false;
            if (viewFilter && item.view_type !== viewFilter) return false;
            if (keyword && !item.title.toLowerCase().includes(keyword.toLowerCase())) {
                return false;
            }
            return true;
        });
    }, [data, statusFilter, viewFilter, keyword]);

    if (isLoading) return <LoadingSpinner fullscreen label="이력을 불러오는 중입니다..." />;

    if (isError) {
        return (
            <p className={styles.error} role="alert">
                이력을 불러오지 못했습니다. {error?.message}
            </p>
        );
    }

    return (
        <div className={styles.page}>
            <header className={styles.header}>
                <div>
                    <h1 className={styles.title}>History</h1>
                    <p className={styles.subtitle}>
                        전체 {data?.meta?.total ?? 0}건 중 {items.length}건 표시
                    </p>
                </div>
                <Link to="/upload" className={styles.primaryButton}>
                    새 분석 시작
                </Link>
            </header>

            <section className={styles.card}>
                <h2 className={styles.cardTitle}>필터</h2>
                <div className={styles.grid}>
                    <label>
                        <div className="k" style={{ fontSize: 11, color: "var(--text-subtle)" }}>
                            상태
                        </div>
                        <select
                            value={statusFilter}
                            onChange={(event) => setStatusFilter(event.target.value)}
                            style={selectStyle}
                        >
                            <option value="">전체</option>
                            {STATUS_OPTIONS.map((status) => (
                                <option key={status} value={status}>
                                    {status}
                                </option>
                            ))}
                        </select>
                    </label>
                    <label>
                        <div className="k" style={{ fontSize: 11, color: "var(--text-subtle)" }}>
                            View
                        </div>
                        <select
                            value={viewFilter}
                            onChange={(event) => setViewFilter(event.target.value)}
                            style={selectStyle}
                        >
                            <option value="">전체</option>
                            {Object.values(ViewType).map((view) => (
                                <option key={view} value={view}>
                                    {view}
                                </option>
                            ))}
                        </select>
                    </label>
                    <label>
                        <div className="k" style={{ fontSize: 11, color: "var(--text-subtle)" }}>
                            제목 검색
                        </div>
                        <input
                            value={keyword}
                            onChange={(event) => setKeyword(event.target.value)}
                            placeholder="제목 일부"
                            style={selectStyle}
                        />
                    </label>
                </div>
            </section>

            {items.length === 0 ? (
                <div className={styles.empty}>조건에 맞는 Case가 없습니다.</div>
            ) : (
                <section className={styles.card}>
                    <div className={styles.tableWrap}>
                        <table className={styles.table}>
                            <thead>
                                <tr>
                                    <th>제목</th>
                                    <th>View</th>
                                    <th>상태</th>
                                    <th>생성일</th>
                                    <th>바로가기</th>
                                </tr>
                            </thead>
                            <tbody>
                                {items.map((item) => (
                                    <tr key={item.id}>
                                        <td>
                                            <Link to={`/cases/${item.id}`}>{item.title}</Link>
                                        </td>
                                        <td>{item.view_type}</td>
                                        <td>
                                            <span
                                                className={`${styles.badge} ${styles.badgeNeutral}`}
                                            >
                                                {item.status}
                                            </span>
                                        </td>
                                        <td>{formatDateTime(item.created_at)}</td>
                                        <td>
                                            <Link
                                                to={`/cases/${item.id}/results`}
                                                style={{ marginRight: 12 }}
                                            >
                                                결과
                                            </Link>
                                            <Link to={`/cases/${item.id}/report`}>리포트</Link>
                                        </td>
                                    </tr>
                                ))}
                            </tbody>
                        </table>
                    </div>
                </section>
            )}
        </div>
    );
}

const selectStyle = {
    width: "100%",
    padding: "8px 10px",
    border: "1px solid var(--border)",
    borderRadius: "var(--radius-md)",
    background: "var(--bg)",
    color: "var(--text)",
    fontSize: 14,
};

export default HistoryPage;
