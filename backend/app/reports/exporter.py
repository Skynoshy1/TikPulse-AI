from app.schemas.contracts import AnalysisReport


def render_markdown_report(report: AnalysisReport) -> str:
    lines: list[str] = [
        f"# TikPulse AI — Channel Intelligence Report: @{report.channel.username}",
        "",
        f"- **Niche:** `{report.channel.niche.value}`",
        f"- **Data Source:** `{report.data_source}`",
        f"- **Demo Mode:** `{report.is_demo}` | **Cached:** `{report.is_cached}`",
        f"- **DNA Confidence:** `{report.dna.confidence:.2f}`",
    ]
    if report.ideation_meta:
        m = report.ideation_meta
        lines.append(
            f"- **Ideation:** model=`{m.get('model_used')}` | latency=`{m.get('latency_sec')}s` | "
            f"valid=`{m.get('valid_count')}` | rejected=`{m.get('rejected_count')}`"
        )
        if m.get("fallback_reason"):
            lines.append(f"- **Fallback Reason:** `{m.get('fallback_reason')}`")
    lines.extend([
        "",
        "## 1. Channel DNA — Content Pillars",
    ])
    for p in report.dna.pillars:
        lines.append(
            f"- **{p.label}** ({p.share_pct:.1f}% | avg_eng={p.avg_engagement or 0:.4f} | conf={p.confidence:.2f})"
        )

    lines.extend(["", "## 2. Voice Profile", f"- **Tone:** {report.dna.voice_profile.tone}"])
    for h in report.dna.voice_profile.hook_patterns:
        lines.append(f"  - Hook: *{h}*")

    lines.extend(["", "## 3. Top Best-Fit Trends"])
    for t in report.trends[:5]:
        lines.append(
            f"- **{t.trend_name}** | Opportunity={t.opportunity_score:.3f} | Fit={t.trend_fit_score:.3f} | Trend={t.trend_score:.3f}"
        )

    lines.extend(["", "## 4. Anti-Trend List (Tránh sử dụng)"])
    if not report.anti_trends:
        lines.append(
            "- Không phát hiện Anti-Trend theo tiêu chí hiện tại "
            "(ngưỡng: Declining, hoặc semantic_similarity < 0.35, hoặc trend_fit_score < 0.45, hoặc brand_safety_fit < 0.50)."
        )
    else:
        for a in report.anti_trends[:5]:
            lines.append(f"- **{a.trend_name}** — Lý do: {a.anti_trend_reason}")

    lines.extend(["", "## 5. Grounded Video Ideas (Offline/Demo Ideation)"])
    for idx, idea in enumerate(report.ideas, 1):
        lines.append(f"### {idx}. {idea.title}")
        lines.append(f"- **Hook 3s:** {idea.hook_3s}")
        lines.append(f"- **Trend ID:** `{idea.trend_id}` | **Audio:** `{idea.audio_id}`")
        lines.append(f"- **Hashtags:** {', '.join('#' + h for h in idea.hashtags)}")
        lines.append(f"- **Evidence Video IDs:** {', '.join(idea.evidence_video_ids)}")
        lines.append("- **Outline:**")
        for i, step in enumerate(idea.outline, 1):
            lines.append(f"  {i}. {step}")
        lines.append("")

    return "\n".join(lines)
