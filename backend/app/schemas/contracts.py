from datetime import datetime
from enum import Enum
from typing import Any
from uuid import UUID

from pydantic import BaseModel, Field


class Niche(str, Enum):
    TECH_AI = "tech_ai"
    EDUCATION_SKILLS = "education_skills"
    LIFESTYLE_REVIEW = "lifestyle_review"


class CompletenessStatus(str, Enum):
    COMPLETE = "complete"
    PARTIAL = "partial"
    MISSING_METRICS = "missing_metrics"


class TrendType(str, Enum):
    HASHTAG = "hashtag"
    AUDIO = "audio"
    TOPIC = "topic"
    FORMAT = "format"


class LifecycleStage(str, Enum):
    EMERGING = "Emerging"
    RISING = "Rising"
    PEAK = "Peak"
    DECLINING = "Declining"


class JobStatus(str, Enum):
    QUEUED = "queued"
    VALIDATING_CHANNEL = "validating_channel"
    COLLECTING_VIDEOS = "collecting_videos"
    TRANSCRIBING_AUDIO = "transcribing_audio"
    ANALYZING_DNA = "analyzing_dna"
    SCORING_TRENDS = "scoring_trends"
    GENERATING_IDEAS = "generating_ideas"
    VALIDATING_EVIDENCE = "validating_evidence"
    COMPLETED = "completed"
    FAILED = "failed"
    FALLBACK_DEMO = "fallback_demo"
    CANCELLED = "cancelled"


class IdeaObjective(str, Enum):
    DISCOVERY = "discovery"
    SAVES = "saves"
    COMMENTS = "comments"
    PRODUCT_INTEREST = "product_interest"


class ProductionDifficulty(str, Enum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"


class ChannelSnapshot(BaseModel):
    username: str
    display_name: str | None = None
    avatar_url: str | None = None
    niche: Niche
    follower_count: int | None = Field(default=None, ge=0)
    source: str
    is_demo: bool = False
    last_collected_at: datetime | None = None


class VideoRecord(BaseModel):
    external_video_id: str
    source: str
    url: str | None = None
    caption: str | None = None
    hashtags: list[str] = Field(default_factory=list)
    audio_id: str | None = None
    duration_sec: int | None = Field(default=None, ge=0)
    published_at: datetime | None = None
    view_count: int | None = Field(default=None, ge=0)
    like_count: int | None = Field(default=None, ge=0)
    comment_count: int | None = Field(default=None, ge=0)
    share_count: int | None = Field(default=None, ge=0)
    is_demo: bool = False
    completeness_status: CompletenessStatus = CompletenessStatus.PARTIAL
    collected_at: datetime
    raw_payload: dict[str, Any] | None = None


class TrendSignal(BaseModel):
    type: TrendType
    external_id: str
    name: str
    niche: Niche
    source: str
    source_url: str | None = None
    is_demo: bool = False
    video_count: int = Field(ge=0)
    total_views: int | None = Field(default=None, ge=0)
    total_likes: int | None = Field(default=None, ge=0)
    total_comments: int | None = Field(default=None, ge=0)
    total_shares: int | None = Field(default=None, ge=0)
    creator_count: int | None = Field(default=None, ge=0)
    median_views_per_video: float | None = Field(default=None, ge=0.0)
    captured_at: datetime


class ContentPillarOut(BaseModel):
    id: UUID | None = None
    label: str
    description: str | None = None
    share_pct: float = Field(ge=0.0, le=100.0)
    avg_engagement: float | None = Field(default=None, ge=0.0)
    representative_video_ids: list[str] = Field(default_factory=list)
    confidence: float = Field(ge=0.0, le=1.0)


class VoiceProfileOut(BaseModel):
    tone: str | None = None
    sentence_style: str | None = None
    common_phrases: list[str] = Field(default_factory=list)
    hook_patterns: list[str] = Field(default_factory=list)
    cta_patterns: list[str] = Field(default_factory=list)
    example_video_ids: list[str] = Field(default_factory=list)


class ChannelDNA(BaseModel):
    channel_username: str
    niche: Niche
    pillars: list[ContentPillarOut] = Field(min_length=1, max_length=5)
    voice_profile: VoiceProfileOut
    confidence: float = Field(ge=0.0, le=1.0)
    is_demo: bool = False


class TrendScoreOut(BaseModel):
    trend_id: UUID | None = None
    trend_name: str
    trend_type: TrendType
    velocity_score: float
    acceleration_score: float
    saturation_penalty: float = 0.0
    trend_score: float
    lifecycle_stage: LifecycleStage
    confidence: float = Field(ge=0.0, le=1.0)
    formula_version: str = "v1.0"


class TrendFitResult(BaseModel):
    trend_id: UUID
    trend_name: str
    trend_type: str | None = None
    source_url: str | None = None
    trend_score: float
    trend_fit_score: float = Field(ge=0.0, le=1.0)
    opportunity_score: float = Field(ge=0.0)
    lifecycle_label: str | None = None
    fit_label: str | None = None
    short_title: str | None = None
    what_it_is: str | None = None
    why_it_fits: str | None = None
    how_to_film: str | None = None
    highlight_tip: str | None = None
    caution_note: str | None = None
    components: dict[str, float] = Field(default_factory=dict)
    explanation: str
    is_anti_trend: bool = False
    anti_trend_reason: str | None = None


class IdeaRecommendation(BaseModel):
    title: str
    objective: IdeaObjective
    content_pillar_id: UUID | None = None
    trend_id: UUID
    audio_id: str | None = None
    hashtags: list[str] = Field(default_factory=list)
    hook_3s: str
    outline: list[str] = Field(min_length=3, max_length=3)
    cta: str
    production_difficulty: ProductionDifficulty
    fit_explanation: str
    risk_notes: list[str] = Field(default_factory=list)
    evidence_video_ids: list[str] = Field(default_factory=list)
    growth_estimate_label: str | None = None


class AnalysisCreateRequest(BaseModel):
    channel_input: str = Field(min_length=2, description="TikTok @username or public profile URL")
    niche: Niche | None = None
    force_refresh: bool = False


class AnalysisJobOut(BaseModel):
    job_id: UUID
    status: JobStatus
    current_step: str | None = None
    progress_pct: int = Field(ge=0, le=100)
    error_code: str | None = None
    error_message: str | None = None
    is_demo: bool = False


class AnalyzedVideoOut(BaseModel):
    external_video_id: str
    url: str
    thumbnail_url: str | None = None
    caption: str | None = None
    thumbnail_url: str | None = None
    published_at: datetime | None = None
    collected_at: datetime | None = None
    views: int | None = None
    likes: int | None = None
    transcription_status: str | None = None
    transcript_status_label: str = "Chưa có dữ liệu lời thoại"


class ProfileScreenshotOut(BaseModel):
    status: str = "disabled"
    image_url: str | None = None
    captured_at: datetime | None = None
    message: str | None = None


class ReferenceVideoOut(BaseModel):
    external_video_id: str
    url: str
    channel_username: str
    caption: str | None = None
    thumbnail_url: str | None = None
    published_at: datetime | None = None
    collected_at: datetime | None = None
    views: int | None = None
    likes: int | None = None
    comments: int | None = None
    shares: int | None = None
    hashtags: list[str] = Field(default_factory=list)
    audio_title: str | None = None
    source_query: str
    reference_group: str = "same_topic"  # "same_topic" | "off_topic_craft"
    data_label: str = "video tham khảo đang có tương tác tốt"
    is_live: bool = True
    why_selected: str = ""
    what_to_learn: str = ""
    how_to_adapt: str = ""
    opening_and_shots: str = ""


class DiagnosisSolutionOut(BaseModel):
    problem_title: str
    suggestion: str
    why_it_helps: str
    evidence_text: str = ""


class ChannelDiagnosisOut(BaseModel):
    main_topic: str
    target_audience: str
    performance_assessment: str
    problems: list[str] = Field(default_factory=list)
    solutions: list[DiagnosisSolutionOut] = Field(default_factory=list)


class AnalysisReport(BaseModel):
    job_id: UUID
    channel: ChannelSnapshot
    dna: ChannelDNA
    trends: list[TrendFitResult] = Field(default_factory=list)
    anti_trends: list[TrendFitResult] = Field(default_factory=list)
    ideas: list[IdeaRecommendation] = Field(default_factory=list)
    data_source: str
    collected_at: datetime | None = None
    is_cached: bool = False
    is_demo: bool = False
    ideation_meta: dict[str, Any] | None = None
    detected_niche_label: str | None = None
    niche_confidence_label: str | None = None
    channel_summary: dict[str, Any] | None = None
    growth_disclaimer: str | None = None
    analyzed_videos: list[AnalyzedVideoOut] = Field(default_factory=list)
    profile_screenshot: ProfileScreenshotOut | None = None
    reference_videos: list[ReferenceVideoOut] = Field(default_factory=list)
    reference_discovery_note: str | None = None
    channel_diagnosis: ChannelDiagnosisOut | None = None
