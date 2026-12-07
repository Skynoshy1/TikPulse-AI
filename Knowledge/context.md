# context.md — TikPulse AI Current Project Context

## 1. How to Use This File

This file gives agents the current shared context for TikPulse AI so they do not need to reread every source document before starting routine work.

Agents must still follow:

- `Requirement.md` for mandatory rules and acceptance criteria.
- `SKILL.md` for agent roles, capabilities, and workflows.

For deep implementation detail, consult:

- Project Brief v1.1
- Requirement, Scope & Risk Specification v1.0
- Implementation Blueprint v1.0

Last updated: 2026-12-06

## 2. Project Summary

**Project:** TikPulse AI

**Positioning:** Channel Intelligence & Trend-Fit Decision System for TikTok.

**Core idea:** TikPulse AI analyzes the DNA of a specific TikTok channel, detects rising trends inside the channel's niche, scores how well each trend fits that channel, and generates evidence-backed video ideas in the channel's voice.

TikPulse AI is not merely an AI idea generator. The main value is the decision layer between channel data and trend data.

## 3. Problem Being Solved

New creators and SMEs often face three problems:

1. They run out of content ideas while trying to maintain a consistent channel identity.
2. They discover trends too late, after the trend has peaked or started declining.
3. They copy mass-market trends that attract the wrong audience and dilute channel positioning.

Generic LLMs often make the problem worse because they generate generic ideas, use outdated or invented hashtags/audio, ignore the channel's audience, and fail to preserve the creator's voice.

## 4. Target Users

- Emerging creators building a personal brand.
- SMEs and shop owners operating their own TikTok channels.
- Social Media or Content Executives managing multiple channels.

The MVP should prioritize a clear, demonstrable workflow for a creator or SME analyzing one public channel in one of the approved niches.

## 5. MVP Niches

The MVP covers exactly three niches:

1. Technology & AI
2. Education & Skills
3. Lifestyle & Review

Agents must not expand to every industry during MVP.

## 6. Competitive Context

TikTok already provides AI and trend tools inside its ecosystem:

- **TikTok Tako:** Conversational assistant for search, discovery, questions about videos, comments, captions, hooks, outlines, and hashtags.
- **Creator Search Insights:** Shows topics people search for and content gaps with demand but limited supply.
- **AI Outline:** Generates titles, hashtags, hooks, and six-part outlines from a prompt or searched topic.
- **Creative Center Trends:** Shows trending hashtags, songs, creators, and videos by region or industry.

These tools cover much of the generic “ask AI for an idea” use case. TikPulse AI therefore must differentiate through:

- Longitudinal analysis of a specific channel.
- Content Pillar and Voice Profile extraction.
- Niche trend lifecycle detection.
- Explainable Trend-Fit Scoring.
- Anti-Trend recommendations.
- Evidence Cards with real video, audio, hashtag, and snapshot references.
- Operator workflow and exportable reports.

## 7. Current Project State

As of 2026-12-06, the project is in the design and preparation stage.

Completed documents:

- Project Brief v1.1, including competitive analysis and differentiation.
- Requirement, Scope & Risk Specification v1.0.
- Implementation Blueprint v1.0.
- Agent skill, requirement, and context files.

Database decision: TikPulse AI will use **Supabase PostgreSQL + pgvector** for MVP. This satisfies the PostgreSQL/pgvector requirement while reducing database operations work. FastAPI workers and Redis remain responsible for long-running analysis jobs.

The next implementation stage is **Phase 1: Data & Schema**.

Immediate Phase 1 priorities:

1. Finalize taxonomy for the three niches.
2. Create the Supabase PostgreSQL/pgvector schema and SQL migrations in Git.
3. Define Pydantic data contracts.
4. Test at least two data-source approaches.
5. Collect a demo dataset of at least 10 channels and 150 trend videos.
6. Build JSON/CSV import before depending entirely on live collection.
7. Test schema, deduplication, cache, and fallback behavior.
8. Measure ASR latency on 20 sample videos.

No production implementation should be assumed complete unless verified in the repository and supported by test evidence.

## 8. MVP Scope Summary

### In scope

- Web Dashboard with channel input and niche selection.
- Metadata and audio-only collection for 15–20 representative videos.
- Vietnamese ASR with Whisper.
- Embedding and Content Pillar analysis.
- Trend data for the three approved niches.
- Semantic matching between channel DNA and trends.
- Generation of 3–5 ideas with hooks and outlines.
- Twenty-four-hour analysis cache.
- Markdown/PDF export.
- Cached/Demo fallback.

### Out of scope

- Computer Vision.
- Automatic posting or account management.
- Real-time scanning of every industry.
- TikTok Shop and paid Ads analytics.
- LLM fine-tuning.
- Commenter-level profiling.

## 9. Reference Architecture

```text
React Dashboard
    -> FastAPI API
    -> Redis Queue
    -> Worker Pool
        -> Data Collector
        -> AI/ML Engine
    -> Supabase PostgreSQL + pgvector
    -> Supabase Storage
    -> External Models
```

### Frontend

- React
- Vite
- TypeScript
- Tailwind CSS

Main surfaces:

- Analysis Setup
- Pipeline Progress
- DNA Fingerprint
- Trend Lifecycle Map
- Idea Cards
- Evidence Cards
- Anti-Trend List
- Report Export

### Backend

- FastAPI
- Pydantic schemas
- Redis-backed background jobs
- Server-Sent Events with polling fallback
- Structured error codes
- Latency logging per pipeline step

### Data and ML

- Supabase PostgreSQL + pgvector as the primary structured and vector store
- Supabase Storage for exported reports and approved temporary files
- SQL migrations in Git, Row Level Security, and backend-only service-role credentials
- DataSourceAdapter pattern
- faster-whisper or Whisper API
- Vietnamese text normalization
- BGE-M3 or equivalent multilingual/Vietnamese embedding model
- Taxonomy + embeddings + constrained clustering for Channel DNA
- Trend snapshots and versioned scoring formulas
- LLM structured output with Citation Validator

## 10. Core Pipeline

```text
Validate channel
-> Collect 15-20 representative videos
-> Download audio-only
-> Transcribe Vietnamese speech
-> Clean text and extract features
-> Create embeddings
-> Identify Content Pillars and Voice Profile
-> Retrieve niche trends
-> Calculate Trend Score and lifecycle
-> Calculate Trend-Fit Score
-> Generate 3-5 ideas
-> Validate evidence and IDs
-> Render report and export
```

Job states:

```text
queued
-> validating_channel
-> collecting_videos
-> transcribing_audio
-> analyzing_dna
-> scoring_trends
-> generating_ideas
-> validating_evidence
-> completed
```

Failure states:

```text
failed
fallback_demo
cancelled
```

## 11. Core Data Model

Primary tables:

| Table | Purpose |
|---|---|
| `channels` | Channel identity, niche, source, cache state |
| `videos` | Video metadata and engagement metrics |
| `transcripts` | Raw and cleaned transcript, hook, ASR confidence |
| `video_features` | Topic, format, CTA, tone, embedding, performance features |
| `content_pillars` | Pillar label, share, performance, representative videos, confidence |
| `voice_profiles` | Tone, hook patterns, CTA patterns, common phrases, examples |
| `trend_entities` | Hashtag, audio, topic, and format trend entities |
| `trend_snapshots` | Time-series trend metrics |
| `trend_scores` | Velocity, acceleration, saturation, lifecycle, confidence |
| `analysis_jobs` | Pipeline status and progress |
| `idea_recommendations` | Generated ideas, fit score, risks, evidence |
| `data_sources` | Source provenance and collection status |

Every collected record needs source and collection timestamp. Every score needs formula version.

## 12. Channel DNA Approach

The Channel DNA Engine analyzes:

- Caption
- Hashtags
- Transcript
- Audio ID
- Duration
- Publication time
- Views, likes, comments, and shares
- Hook in the first three seconds
- Content format
- CTA
- Tone and voice
- Audience pain or subject

Important design decision:

> With only 15–20 videos, BERTopic must not be the primary clustering method by default. Use niche taxonomy + embeddings + constrained clustering + evidence-based LLM labeling. Evaluate BERTopic/HDBSCAN separately or use them on larger trend corpora.

DNA output includes:

- 3–5 Content Pillars
- Pillar share
- Pillar performance
- Representative videos
- Hook patterns
- Voice Profile
- Confidence

## 13. Trend Radar Approach

Trend entities include:

- Hashtags
- Audio
- Topics
- Content formats

The system stores snapshots over time. A single scrape does not prove velocity.

Trend signals include:

- Velocity
- Acceleration
- Saturation
- Creator Diversity
- Engagement Quality
- Niche Relevance

Lifecycle stages:

- Emerging
- Rising
- Peak
- Declining

Reference Trend Score:

```text
Trend Score =
  35% Velocity percentile
+ 20% Acceleration percentile
+ 20% Niche Relevance
+ 15% Creator Diversity
+ 10% Engagement Quality
- Saturation Penalty
```

## 14. Trend-Fit Approach

Trend strength and channel fit are separate scores.

Reference Trend-Fit Score:

```text
Trend-Fit Score =
  30% Semantic Similarity with Content Pillars
+ 20% Audience Intent Fit
+ 15% Format Capability Fit
+ 15% Brand Safety Fit
+ 10% Production Feasibility
+ 10% Novelty

Opportunity Score =
  Trend Score x Trend-Fit Score x Confidence
```

The dashboard must explain score components. A single unexplained number is not acceptable.

The Anti-Trend List contains trends that are popular but unsuitable because they are off-positioning, saturated, declining, expensive to produce, or risky for the brand.

## 15. Ideation and Grounding

The Ideation Engine receives:

- Content Pillars
- Voice Profile
- Representative high-performing channel videos
- Top trends by Opportunity Score
- Trend evidence videos
- Approved audio and hashtag IDs

The LLM generates 3–5 structured ideas. Each idea includes:

- Title
- Objective
- Content Pillar
- Applied trend
- Audio and hashtags
- Three-second hook
- Three-part outline
- CTA
- Production difficulty
- Fit explanation
- Risk notes
- Evidence video IDs

Citation Validator rules:

- Trend ID must exist.
- Audio ID must exist when supplied.
- Every hashtag must come from the approved list.
- Evidence video IDs must exist.
- Metrics must come from Supabase through FastAPI, not from LLM text.
- Invalid ideas are repaired once or rejected.

## 16. Performance and Cost Targets

- New channel analysis: at most 90 seconds.
- Cached channel response: at most 3 seconds.
- Trend data freshness: within 24 hours.
- Analysis cache: 24 hours.
- Topic-label consistency: at least 90%.
- Fabricated Audio/Hashtag IDs: 0%.

Cost controls:

- Cache analysis and embeddings.
- Send only representative evidence and Top-K trends to the LLM.
- Use cost-efficient models for classification and labeling.
- Set API spending hard limits.
- Use local models for development and automated tests when practical.

## 17. Evaluation Targets

| Objective | Target |
|---|---|
| OBJ-1 | Content Pillar accuracy at least 80% on 10 channels across 3 niches |
| OBJ-2 | Trend data within 24 hours and Top 10 Emerging signals identified |
| OBJ-3 | 100% cited audio/hashtag IDs traceable across 50 scripts |
| OBJ-4 | Context and voice fit at least 4.0/5.0 in blind review |
| OBJ-5 | New channel within 90 seconds; cached channel within 3 seconds |

A useful differentiation test is a blind comparison against Tako and AI Outline on the same channel, scored for DNA fit, voice, trend grounding, feasibility, and evidence quality.

## 18. Main Risks

| Code | Risk | Current mitigation |
|---|---|---|
| R-01 | TikTok blocks IP or changes structure | Adapter, rate limit, cache, import, demo fallback |
| R-02 | ASR latency exceeds 90 seconds | Low-bitrate audio, faster-whisper int8, bounded parallelism |
| R-03 | Vietnamese slang and music corrupt transcripts | Caption + hashtag + transcript fusion, teencode dictionary |
| R-04 | LLM ideas are generic or off-tone | Voice Profile, real hook few-shot examples, blind review |
| R-05 | API cost exceeds budget | Hard limit, caching, batch embedding, cheaper models |
| R-06 | Small-sample clustering is unstable | Taxonomy, constrained clustering, confidence |
| R-07 | Trend Score creates false certainty | Confidence and component explanation |
| R-08 | Audio storage creates cost/copyright risk | Temporary storage and deletion after ASR |
| R-09 | Model/prompt drift | Version recording and regression tests |

## 19. Roadmap

| Period | Focus | Definition of Done |
|---|---|---|
| Week 1 | Data Spike | Schema direction, taxonomy, demo dataset, source limits known |
| Week 2 | Ingestion | Adapter, import, cache, fallback, provenance |
| Week 3 | ASR & NLP | Twenty videos processed with transcript confidence |
| Week 4 | DNA Engine | Content Pillars, Voice Profile, representative evidence |
| Week 5 | Trend Radar | Snapshots, lifecycle, Top 10 Emerging per niche |
| Week 6 | Matching & Ideation | Trend-Fit, Anti-Trend, grounded ideas, validator |
| Week 7 | Dashboard | Complete user flow and report export |
| Week 8 | QA & Demo | OBJ evaluation, blind review, latency optimization, Docker |

## 20. Agent Operating Reminder

Before starting a task, every agent must:

1. Read this context.
2. Read the mandatory rules in `Requirement.md`.
3. Identify the relevant skill pack in `SKILL.md`.
4. Trace the task to requirement codes.
5. Inspect the current repository state.
6. Implement the smallest complete change.
7. Test and inspect actual output.
8. Hand off with evidence, limitations, and next step.

Agents must not invent data, hide uncertainty, expand MVP scope silently, or present demo data as live data.
