import styles from "./LoadingSpinner.module.css";

/**
 * 로딩 스피너
 *
 * @param {{ label?: string, fullscreen?: boolean }} props
 */
function LoadingSpinner({ label = "불러오는 중...", fullscreen = false }) {
    return (
        <div className={fullscreen ? styles.fullscreen : styles.inline} role="status" aria-live="polite">
            <span className={styles.spinner} aria-hidden="true" />
            {label ? <span className={styles.label}>{label}</span> : null}
        </div>
    );
}

export default LoadingSpinner;
