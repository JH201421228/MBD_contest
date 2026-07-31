import { Link } from "react-router-dom";

import styles from "./NotFoundPage.module.css";

function NotFoundPage() {
    return (
        <div className={styles.page}>
            <p className={styles.code}>404</p>
            <h1 className={styles.title}>페이지를 찾을 수 없습니다</h1>
            <p className={styles.description}>주소가 변경되었거나 삭제된 페이지입니다.</p>
            <Link to="/home" className={styles.link}>
                Home으로 이동
            </Link>
        </div>
    );
}

export default NotFoundPage;
