"""리포트 렌더링 (02_FUNCTIONAL_SPEC RPT-001 ~ RPT-003).

VLM을 재호출하지 않고 저장된 해석 스냅샷만 렌더링하는 결정적 처리다.
VLM 생성 텍스트는 반드시 escape 후 삽입한다 (11_SECURITY_PRIVACY).
"""

from __future__ import annotations

from html import escape

DISCLAIMER = "본 서비스는 연구용 프로토타입이며 임상 진단 또는 치료 결정에 사용할 수 없습니다."
AI_NOTICE = "본 소견은 외부 VLM이 생성한 서술이며, 병변 위치나 진단을 확정하지 않습니다."

RISK_LABELS = {
    "LOW": ("낮음", "#2f855a"),
    "INTERMEDIATE": ("중간", "#b7791f"),
    "HIGH": ("높음", "#c53030"),
}

SEVERITY_LABELS = {
    "NORMAL": "정상",
    "BORDERLINE": "경계",
    "ABNORMAL": "이상",
}


def _e(value) -> str:
    """None 안전 escape."""
    if value is None:
        return "-"
    return escape(str(value), quote=True)


def _risk_badge(snapshot: dict) -> str:
    if snapshot.get("insufficient_evidence"):
        return '<span class="badge badge-hold">판단 보류</span>'

    risk = snapshot.get("risk_level")
    label, color = RISK_LABELS.get(risk, (risk or "-", "#5a6572"))
    return f'<span class="badge" style="background:{color}">{_e(label)}</span>'


def _findings_rows(snapshot: dict) -> str:
    rows = []
    for finding in snapshot.get("findings") or []:
        severity = finding.get("severity")
        rows.append(
            "<tr>"
            f"<td>{_e(finding.get('region'))}</td>"
            f"<td>{_e(finding.get('observation'))}</td>"
            f"<td>{_e(SEVERITY_LABELS.get(severity, severity))}</td>"
            "</tr>"
        )
    return "\n".join(rows) or '<tr><td colspan="3">소견 없음</td></tr>'


def _evidence_rows(snapshot: dict) -> str:
    rows = []
    for item in snapshot.get("evidence") or []:
        rows.append(
            "<tr>"
            f"<td>{_e(item.get('claim'))}</td>"
            f"<td>{_e(item.get('source'))}</td>"
            f"<td><code>{_e(item.get('reference'))}</code></td>"
            "</tr>"
        )
    return "\n".join(rows) or '<tr><td colspan="3">근거 없음</td></tr>'


def _sector_rows(metrics: dict) -> str:
    rows = []
    for sector in metrics.get("sectors") or []:
        fs = sector.get("fractional_shortening")
        fs_text = f"{fs:.3f}" if isinstance(fs, (int, float)) else "-"
        flag = "예" if sector.get("hypokinetic_candidate") else "아니오"
        rows.append(
            "<tr>"
            f"<td>{_e(sector.get('name'))}</td>"
            f"<td>{fs_text}</td>"
            f"<td>{flag}</td>"
            "</tr>"
        )
    return "\n".join(rows) or '<tr><td colspan="3">지표 없음</td></tr>'


def _limitations(snapshot: dict) -> str:
    items = snapshot.get("limitations") or []
    if not items:
        return "<li>없음</li>"
    return "\n".join(f"<li>{_e(item)}</li>" for item in items)


def render_html(snapshot: dict) -> str:
    """snapshot은 reports.snapshot_json에 저장되는 불변 데이터다."""
    case = snapshot.get("case") or {}
    video = snapshot.get("video") or {}
    quality = snapshot.get("quality") or {}
    segmentation = snapshot.get("segmentation") or {}
    metrics = snapshot.get("lv_metrics") or {}
    models = snapshot.get("models") or {}

    ef_proxy = metrics.get("ef_proxy")
    ef_text = f"{ef_proxy}%" if ef_proxy is not None else "-"

    return f"""<!doctype html>
<html lang="ko">
<head>
<meta charset="utf-8">
<title>EchoMI Assist 리포트 — {_e(case.get('title'))}</title>
<style>
  * {{ box-sizing: border-box; }}
  body {{
    font-family: "Pretendard", -apple-system, "Segoe UI", "Malgun Gothic", sans-serif;
    color: #1a202c; margin: 0; padding: 32px; line-height: 1.6; background: #fff;
  }}
  .wrap {{ max-width: 840px; margin: 0 auto; }}
  .disclaimer {{
    background: #b7791f; color: #fff; padding: 10px 16px; border-radius: 6px;
    font-weight: 700; font-size: 13px; text-align: center; margin-bottom: 24px;
  }}
  h1 {{ font-size: 22px; margin: 0 0 4px; }}
  h2 {{ font-size: 15px; color: #5a6572; margin: 32px 0 12px;
       border-bottom: 1px solid #d9dee5; padding-bottom: 6px; }}
  .sub {{ color: #5a6572; font-size: 13px; margin: 0 0 20px; }}
  .badge {{ display: inline-block; padding: 3px 12px; border-radius: 999px;
            color: #fff; font-size: 13px; font-weight: 700; }}
  .badge-hold {{ background: #5a6572; }}
  .grid {{ display: grid; grid-template-columns: repeat(4, 1fr); gap: 16px; }}
  .cell .k {{ font-size: 11px; color: #8a93a0; }}
  .cell .v {{ font-size: 14px; font-weight: 600; }}
  table {{ width: 100%; border-collapse: collapse; font-size: 13px; }}
  th, td {{ padding: 8px 10px; border-bottom: 1px solid #e6eaef; text-align: left;
            vertical-align: top; }}
  th {{ background: #f5f7fa; font-size: 12px; color: #5a6572; }}
  code {{ background: #f5f7fa; padding: 1px 5px; border-radius: 3px; font-size: 12px; }}
  .ai {{ background: #e8f1f7; border-left: 3px solid #1f5f8b; padding: 12px 16px;
         border-radius: 4px; font-size: 13px; }}
  .ai .tag {{ display: inline-block; background: #1f5f8b; color: #fff; font-size: 11px;
              font-weight: 700; padding: 1px 8px; border-radius: 3px; margin-bottom: 8px; }}
  .foot {{ margin-top: 40px; padding-top: 16px; border-top: 1px solid #d9dee5;
           font-size: 11px; color: #8a93a0; }}
  ul {{ margin: 0; padding-left: 20px; font-size: 13px; }}
</style>
</head>
<body>
<div class="wrap">
  <div class="disclaimer">{_e(DISCLAIMER)}</div>

  <h1>{_e(case.get('title'))}</h1>
  <p class="sub">Case {_e(case.get('id'))} · {_e(case.get('view_type'))} ·
     생성 {_e(snapshot.get('generated_at'))}</p>

  <h2>결과 요약</h2>
  <div class="grid">
    <div class="cell"><div class="k">Risk Level</div><div class="v">{_risk_badge(snapshot)}</div></div>
    <div class="cell"><div class="k">VLM Confidence</div><div class="v">{_e(snapshot.get('confidence'))}</div></div>
    <div class="cell"><div class="k">EF-proxy (area-based)</div><div class="v">{ef_text}</div></div>
    <div class="cell"><div class="k">Quality</div><div class="v">{_e(quality.get('decision'))} ({_e(quality.get('overall_score'))})</div></div>
  </div>

  <h2>소견 (AI 생성)</h2>
  <div class="ai">
    <span class="tag">AI-generated</span>
    <div>{_e(snapshot.get('summary'))}</div>
  </div>

  <h2>세부 소견</h2>
  <table>
    <thead><tr><th>부위</th><th>관찰</th><th>정도</th></tr></thead>
    <tbody>{_findings_rows(snapshot)}</tbody>
  </table>

  <h2>근거</h2>
  <table>
    <thead><tr><th>주장</th><th>출처</th><th>참조</th></tr></thead>
    <tbody>{_evidence_rows(snapshot)}</tbody>
  </table>

  <h2>LV 정량 지표</h2>
  <div class="grid">
    <div class="cell"><div class="k">ED frame</div><div class="v">{_e(metrics.get('ed_frame_index'))}</div></div>
    <div class="cell"><div class="k">ES frame</div><div class="v">{_e(metrics.get('es_frame_index'))}</div></div>
    <div class="cell"><div class="k">심박수 추정</div><div class="v">{_e(metrics.get('heart_rate_bpm'))} bpm</div></div>
    <div class="cell"><div class="k">Cycle</div><div class="v">{_e(metrics.get('cycle_count'))}</div></div>
  </div>
  <table style="margin-top:16px">
    <thead><tr><th>Sector</th><th>Fractional shortening</th><th>Hypokinetic 후보</th></tr></thead>
    <tbody>{_sector_rows(metrics)}</tbody>
  </table>

  <h2>영상 및 분할</h2>
  <div class="grid">
    <div class="cell"><div class="k">파일</div><div class="v">{_e(video.get('original_filename'))}</div></div>
    <div class="cell"><div class="k">해상도</div><div class="v">{_e(video.get('width'))} × {_e(video.get('height'))}</div></div>
    <div class="cell"><div class="k">FPS</div><div class="v">{_e(video.get('fps'))}</div></div>
    <div class="cell"><div class="k">프레임</div><div class="v">{_e(video.get('frame_count'))}</div></div>
    <div class="cell"><div class="k">평균 신뢰도</div><div class="v">{_e(segmentation.get('mean_confidence'))}</div></div>
    <div class="cell"><div class="k">실패 프레임 비율</div><div class="v">{_e(segmentation.get('failed_frame_ratio'))}</div></div>
    <div class="cell"><div class="k">시간적 일관성</div><div class="v">{_e(segmentation.get('temporal_consistency'))}</div></div>
    <div class="cell"><div class="k">Fallback</div><div class="v">{'사용' if segmentation.get('fallback_used') else '미사용'}</div></div>
  </div>

  <h2>한계</h2>
  <ul>{_limitations(snapshot)}</ul>

  <div class="foot">
    <p>{_e(AI_NOTICE)}</p>
    <p>
      Segmentation: {_e(models.get('npu_endpoint_alias'))} / {_e(models.get('npu_remote_model_id'))}
      (rev {_e(models.get('npu_model_revision'))}) ·
      VLM: {_e(models.get('provider'))} / {_e(models.get('vlm_model'))}
      (prompt {_e(models.get('prompt_version'))})
    </p>
    <p>생성 시각 {_e(snapshot.get('generated_at'))} · Report {_e(snapshot.get('report_id'))}</p>
  </div>
</div>
</body>
</html>
"""


def render_pdf(html: str) -> bytes:
    """HTML을 PDF로 변환한다.

    WeasyPrint는 시스템 라이브러리 의존이 커서 기본 requirements에 넣지 않았다.
    설치되어 있지 않으면 호출자가 HTML로 대체하도록 ImportError를 그대로 올린다.
    """
    from weasyprint import HTML  # noqa: PLC0415

    return HTML(string=html).write_pdf()


def pdf_available() -> bool:
    try:
        import weasyprint  # noqa: F401,PLC0415

        return True
    except Exception:
        return False
