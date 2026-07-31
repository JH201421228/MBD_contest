/**
 * LV area curve 스파크라인. ED/ES 지점을 마커로 표시한다.
 * 차트 라이브러리 없이 SVG로 직접 그린다.
 */
function AreaCurve({ values = [], edIndex, esIndex, width = 720, height = 160 }) {
    if (!values.length) return null;

    const padding = { top: 12, right: 12, bottom: 20, left: 40 };
    const plotWidth = width - padding.left - padding.right;
    const plotHeight = height - padding.top - padding.bottom;

    const min = Math.min(...values);
    const max = Math.max(...values);
    const span = max - min || 1;

    const x = (i) => padding.left + (i / Math.max(values.length - 1, 1)) * plotWidth;
    const y = (v) => padding.top + (1 - (v - min) / span) * plotHeight;

    const line = values.map((v, i) => `${i === 0 ? "M" : "L"} ${x(i).toFixed(1)} ${y(v).toFixed(1)}`).join(" ");
    const area = `${line} L ${x(values.length - 1).toFixed(1)} ${padding.top + plotHeight} L ${x(0).toFixed(1)} ${padding.top + plotHeight} Z`;

    const markers = [
        { index: edIndex, label: "ED", color: "var(--risk-low)" },
        { index: esIndex, label: "ES", color: "var(--risk-high)" },
    ].filter((m) => Number.isInteger(m.index) && m.index >= 0 && m.index < values.length);

    return (
        <svg
            viewBox={`0 0 ${width} ${height}`}
            role="img"
            aria-label="좌심실 면적 곡선"
            style={{ width: "100%", height: "auto" }}
        >
            <line
                x1={padding.left}
                y1={padding.top + plotHeight}
                x2={width - padding.right}
                y2={padding.top + plotHeight}
                stroke="var(--border)"
            />
            <path d={area} fill="var(--primary-subtle)" />
            <path d={line} fill="none" stroke="var(--primary)" strokeWidth="2" />

            {markers.map((marker) => (
                <g key={marker.label}>
                    <line
                        x1={x(marker.index)}
                        y1={padding.top}
                        x2={x(marker.index)}
                        y2={padding.top + plotHeight}
                        stroke={marker.color}
                        strokeDasharray="4 3"
                    />
                    <circle
                        cx={x(marker.index)}
                        cy={y(values[marker.index])}
                        r="4"
                        fill={marker.color}
                    />
                    <text
                        x={x(marker.index)}
                        y={padding.top - 2}
                        fontSize="11"
                        textAnchor="middle"
                        fill={marker.color}
                        fontWeight="700"
                    >
                        {marker.label}
                    </text>
                </g>
            ))}

            <text x={4} y={padding.top + 4} fontSize="10" fill="var(--text-subtle)">
                {max.toFixed(3)}
            </text>
            <text x={4} y={padding.top + plotHeight} fontSize="10" fill="var(--text-subtle)">
                {min.toFixed(3)}
            </text>
            <text
                x={width / 2}
                y={height - 4}
                fontSize="10"
                textAnchor="middle"
                fill="var(--text-subtle)"
            >
                frame →
            </text>
        </svg>
    );
}

export default AreaCurve;
