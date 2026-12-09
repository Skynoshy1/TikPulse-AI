export type Niche = 'tech_ai' | 'education_skills' | 'lifestyle_review';

export interface AnalysisJobOut {
  job_id: string;
  status: string;
  current_step: string | null;
  progress_pct: number;
  error_code: string | null;
  error_message: string | null;
  is_demo: boolean;
}

export interface ContentPillarOut {
  id: string | null;
  label: string;
  description: string | null;
  share_pct: number;
  avg_engagement: number | null;
  representative_video_ids: string[];
  confidence: number;
}

export interface VoiceProfileOut {
  tone: string | null;
  sentence_style: string | null;
  common_phrases: string[];
  hook_patterns: string[];
  cta_patterns: string[];
  example_video_ids: string[];
}

export interface TrendFitResult {
  trend_id: string;
  trend_name: string;
  trend_type?: string | null;
  source_url?: string | null;
  trend_score: number;
  trend_fit_score: number;
  opportunity_score: number;
  lifecycle_label?: string | null;
  fit_label?: string | null;
  short_title?: string | null;
  what_it_is?: string | null;
  why_it_fits?: string | null;
  how_to_film?: string | null;
  highlight_tip?: string | null;
  caution_note?: string | null;
  components: Record<string, number>;
  explanation: string;
  is_anti_trend: boolean;
  anti_trend_reason: string | null;
}

export interface IdeaRecommendation {
  title: string;
  objective: string;
  content_pillar_id: string | null;
  trend_id: string;
  audio_id: string | null;
  hashtags: string[];
  hook_3s: string;
  outline: string[];
  cta: string;
  production_difficulty: string;
  fit_explanation: string;
  risk_notes: string[];
  evidence_video_ids: string[];
  growth_estimate_label?: string | null;
}

export interface AnalysisReport {
  job_id: string;
  channel: {
    username: string;
    display_name: string | null;
    avatar_url?: string | null;
    niche: Niche;
    follower_count: number | null;
    source: string;
    is_demo: boolean;
    last_collected_at: string | null;
  };
  dna: {
    channel_username: string;
    niche: Niche;
    pillars: ContentPillarOut[];
    voice_profile: VoiceProfileOut;
    confidence: number;
    is_demo: boolean;
  };
  trends: TrendFitResult[];
  anti_trends: TrendFitResult[];
  ideas: IdeaRecommendation[];
  data_source: string;
  collected_at: string | null;
  is_cached: boolean;
  is_demo: boolean;
  ideation_meta?: Record<string, unknown> | null;
  detected_niche_label?: string | null;
  niche_confidence_label?: string | null;
  channel_summary?: {
    video_count?: number;
    total_likes?: number | null;
    avg_engagement_pct?: number | null;
    top_pillar?: string | null;
    style_summary?: string | null;
  } | null;
  growth_disclaimer?: string | null;
  analyzed_videos?: AnalyzedVideoOut[];
  reference_videos?: ReferenceVideoOut[];
  reference_discovery_note?: string | null;
  channel_diagnosis?: {
    main_topic: string;
    target_audience: string;
    performance_assessment: string;
    problems: string[];
    solutions: {
      problem_title: string;
      suggestion: string;
      why_it_helps: string;
      evidence_text: string;
    }[];
  } | null;
  profile_screenshot?: {
    status: string;
    image_url?: string | null;
    captured_at?: string | null;
    message?: string | null;
  } | null;
}

export interface ReferenceVideoOut {
  external_video_id: string;
  url: string;
  channel_username: string;
  caption: string | null;
  thumbnail_url: string | null;
  published_at: string | null;
  views: number | null;
  likes: number | null;
  comments: number | null;
  shares: number | null;
  hashtags: string[];
  audio_title: string | null;
  source_query: string;
  reference_group?: string;
  data_label: string;
  is_live: boolean;
  why_selected: string;
  what_to_learn: string;
  how_to_adapt: string;
  opening_and_shots: string;
}

export interface AnalyzedVideoOut {
  external_video_id: string;
  url: string;
  caption: string | null;
  thumbnail_url: string | null;
  published_at: string | null;
  views: number | null;
  likes: number | null;
  transcription_status: string | null;
  transcript_status_label: string;
}
