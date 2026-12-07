import math
from typing import Sequence
from uuid import UUID

from app.schemas.contracts import LifecycleStage, TrendScoreOut, TrendType

FORMULA_VERSION = "v1.0"


def _percentile_ranks(values: Sequence[float]) -> list[float]:
    n = len(values)
    if n == 0:
        return []
    if n == 1:
        return [0.5]
    sorted_vals = sorted(values)
    ranks: list[float] = []
    for v in values:
        idx = sorted_vals.index(v)
        ranks.append(idx / (n - 1))
    return ranks


def classify_lifecycle(
    velocity: float,
    acceleration: float,
    saturation: float,
    video_count: int,
) -> LifecycleStage:
    if velocity < 0 or saturation > 0.6:
        return LifecycleStage.DECLINING
    if velocity >= 0.2 and acceleration > 0 and video_count < 100:
        return LifecycleStage.EMERGING
    if velocity > 0 and acceleration >= 0:
        return LifecycleStage.RISING
    return LifecycleStage.PEAK


def score_niche_trends(
    trends_with_snapshots: Sequence[dict],
) -> list[TrendScoreOut]:
    """Compute Trend Score and Lifecycle Stage within a niche (formula v1.0)."""
    if not trends_with_snapshots:
        return []

    raw_velocities: list[float] = []
    raw_accels: list[float] = []
    raw_saturations: list[float] = []
    raw_diversities: list[float] = []
    raw_engs: list[float] = []
    confidences: list[float] = []

    for item in trends_with_snapshots:
        snaps = sorted(item.get("snapshots", []), key=lambda s: s["captured_at"])
        if len(snaps) >= 2:
            prev, curr = snaps[-2], snaps[-1]
            v_curr = math.log1p(curr.get("video_count", 0)) + math.log1p(curr.get("total_views") or 0)
            v_prev = math.log1p(prev.get("video_count", 0)) + math.log1p(prev.get("total_views") or 0)
            vel = v_curr - v_prev
            if len(snaps) >= 3:
                p2 = snaps[-3]
                v_p2 = math.log1p(p2.get("video_count", 0)) + math.log1p(p2.get("total_views") or 0)
                accel = vel - (v_prev - v_p2)
            else:
                accel = 0.0
            conf = 0.85 if len(snaps) >= 3 else 0.65
        elif len(snaps) == 1:
            curr = snaps[0]
            vel = 0.1 * math.log1p(curr.get("total_views") or 0)
            accel = 0.0
            # Single snapshot cannot prove velocity -> low confidence
            conf = 0.35
        else:
            vel, accel, conf = 0.0, 0.0, 0.2

        curr_snap = snaps[-1] if snaps else {}
        vid_cnt = max(curr_snap.get("video_count", 1), 1)
        creator_cnt = curr_snap.get("creator_count") or 1
        div = min(1.0, creator_cnt / vid_cnt)

        tot_views = max(curr_snap.get("total_views") or 0, 1)
        tot_eng = (
            (curr_snap.get("total_likes") or 0)
            + (curr_snap.get("total_comments") or 0)
            + (curr_snap.get("total_shares") or 0)
        )
        eng_q = min(1.0, tot_eng / tot_views * 10.0)
        sat = min(1.0, vid_cnt / 500.0) if len(snaps) >= 2 else 0.1

        raw_velocities.append(vel)
        raw_accels.append(accel)
        raw_saturations.append(sat)
        raw_diversities.append(div)
        raw_engs.append(eng_q)
        confidences.append(conf)

    vel_pcts = _percentile_ranks(raw_velocities)
    acc_pcts = _percentile_ranks(raw_accels)

    results: list[TrendScoreOut] = []
    for idx, item in enumerate(trends_with_snapshots):
        niche_rel = float(item.get("niche_relevance", 0.8))
        sat_pen = round(0.2 * raw_saturations[idx], 4)
        score = (
            0.35 * vel_pcts[idx]
            + 0.20 * acc_pcts[idx]
            + 0.20 * niche_rel
            + 0.15 * raw_diversities[idx]
            + 0.10 * raw_engs[idx]
            - sat_pen
        )
        score = round(max(0.0, min(1.0, score)), 4)

        snaps = item.get("snapshots", [])
        vid_cnt = snaps[-1].get("video_count", 1) if snaps else 1
        lifecycle = classify_lifecycle(
            raw_velocities[idx],
            raw_accels[idx],
            raw_saturations[idx],
            vid_cnt,
        )

        results.append(
            TrendScoreOut(
                trend_id=UUID(str(item["id"])) if item.get("id") else None,
                trend_name=item["name"],
                trend_type=TrendType(item["type"]),
                velocity_score=round(vel_pcts[idx], 4),
                acceleration_score=round(acc_pcts[idx], 4),
                saturation_penalty=sat_pen,
                trend_score=score,
                lifecycle_stage=lifecycle,
                confidence=confidences[idx],
                formula_version=FORMULA_VERSION,
            )
        )
    return results
