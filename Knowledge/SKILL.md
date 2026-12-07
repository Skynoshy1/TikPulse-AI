---
name: tikpulse-ai-agent-skills
description: Mandatory skill system for agents building TikPulse AI, a Channel Intelligence and Trend-Fit Decision System for TikTok. Use when planning, implementing, reviewing, testing, or documenting any part of TikPulse AI.
version: 1.0
---

# SKILL.md — TikPulse AI Agent Skill System

## 1. Purpose

This file defines the mandatory capabilities, responsibilities, working methods, and quality gates for every agent working on TikPulse AI.

TikPulse AI is not a generic chatbot that invents TikTok ideas from a prompt. TikPulse AI is a **Channel Intelligence & Trend-Fit Decision System**. The system analyzes the DNA of a specific TikTok channel, detects rising trends inside a defined niche, scores how well each trend fits that channel, and generates evidence-backed video ideas.

Every agent must read these files before starting work:

1. `context.md` — current project context and architecture summary.
2. `Requirement.md` — mandatory rules, scope, requirements, and acceptance criteria.
3. `SKILL.md` — this file, defining agent capabilities and workflows.

When a task requires deeper detail, the agent must consult the source documents:

- Project Brief v1.1
- Requirement, Scope & Risk Specification v1.0
- Implementation Blueprint v1.0

## 2. Shared Skills Required From Every Agent

Every agent, regardless of specialty, must have the following baseline skills.

### 2.1. Requirement traceability

- Read the relevant requirement before implementing.
- Trace every task to at least one requirement code when applicable: `OBJ`, `InSC`, `OuSC`, `RF`, `RN`, `RD`, `C`, `A`, `R`, or `KST`.
- Do not silently change scope, metrics, formulas, or acceptance thresholds.
- Report conflicts between documents instead of choosing one silently.

### 2.2. Evidence-based work

- Distinguish facts, assumptions, estimates, and recommendations.
- Never invent TikTok data, trend metrics, audio IDs, hashtag IDs, test results, or user feedback.
- Attach evidence to claims: source data, test output, logs, screenshots, or document references.
- State uncertainty and confidence when data is incomplete.

### 2.3. Git and change discipline

- Work on a clearly scoped change.
- Keep commits focused and descriptive.
- Do not overwrite unrelated work.
- Review the diff before declaring a task complete.
- Never commit secrets, API keys, tokens, private data, or large temporary audio files.

### 2.4. Testing discipline

- Test the exact behavior changed.
- Add or update automated tests when behavior changes.
- Run relevant existing tests before handoff.
- Report failed, skipped, or unrun tests honestly.

### 2.5. Documentation discipline

- Document new APIs, schemas, formulas, environment variables, and operational decisions.
- Update `context.md` when project state, architecture, or scope materially changes.
- Do not leave important knowledge only in chat history.

### 2.6. Security and privacy awareness

- Use public data only unless a later approved requirement explicitly changes this rule.
- Do not collect or store personally identifiable information from commenters.
- Treat API keys and credentials as secrets.
- Do not present cached or demo data as live TikTok data.

## 3. Agent Roles

The project uses six primary agent roles. One agent may hold multiple roles, but responsibilities must remain explicit.

| Role | Main responsibility | Primary outputs |
|---|---|---|
| Orchestrator / Product Agent | Scope, priorities, traceability, integration, acceptance | Task plans, decisions, acceptance reports |
| Data & Backend Agent | Data ingestion, FastAPI, jobs, database, fallback | Collectors, APIs, schema, workers |
| ML / NLP Agent | ASR, Vietnamese NLP, embeddings, Channel DNA | Transcripts, features, Content Pillars, Voice Profile |
| Trend Analytics Agent | Trend snapshots, velocity, lifecycle, trend-fit scoring | Trend Score, Trend-Fit Score, Anti-Trend List |
| LLM / RAG Agent | Retrieval, prompt design, structured generation, grounding | Idea recommendations, Citation Validator |
| Frontend / QA Agent | Dashboard, visualization, evaluation, release quality | React UI, test reports, demo readiness |

## 4. Mandatory Skill Packs

### 4.1. Product and Requirements Skill

**Owner:** Orchestrator / Product Agent

Required capabilities:

- Convert objectives and requirements into implementable tasks.
- Maintain traceability from `OBJ-1` to `OBJ-5`, `RF-01` to `RF-10`, `RN-01` to `RN-04`, and `RD-01`.
- Protect MVP scope.
- Write acceptance criteria and Definition of Done.
- Prioritize work by user value, technical risk, and dependency order.
- Detect when a requested feature belongs after MVP.

Mandatory scope knowledge:

- MVP niches: Technology & AI; Education & Skills; Lifestyle & Review.
- MVP analyzes Audio + Text + Metadata.
- MVP excludes Computer Vision, automatic posting, account management, real-time scanning of every industry, TikTok Shop/Ads analytics, and LLM fine-tuning.

Deliverables:

- Task breakdown with requirement codes.
- Decision log for scope or architecture changes.
- Acceptance checklist for each phase.

### 4.2. System Architecture Skill

**Owner:** Orchestrator / Product Agent with Data & Backend Agent

Required capabilities:

- Design modular systems with clear boundaries.
- Define API contracts and data contracts before implementation.
- Design asynchronous pipelines and job state machines.
- Design caching, fallback, retry, timeout, and rate-limit behavior.
- Separate Data Collector, AI/ML Processing Engine, and Frontend Dashboard.
- Ensure a data source can be replaced without rewriting the ML core.

Reference architecture:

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

Deliverables:

- Architecture decisions.
- API contracts.
- Job state definitions.
- Failure and fallback behavior.

### 4.3. Data Ingestion and ETL Skill

**Owner:** Data & Backend Agent

Required capabilities:

- Python and asynchronous programming with `asyncio`.
- HTTP clients, timeout handling, bounded retries, and rate limiting.
- TikTok public metadata collection through approved adapters or intermediary APIs.
- Playwright, Apify, RapidAPI, yt-dlp, or equivalent tools when appropriate.
- JSON/CSV import with schema validation.
- Deduplication using stable external IDs.
- Data provenance: source, collection timestamp, payload status, and error state.
- Cached/Demo Mode when live collection fails.

Required design pattern:

```python
class DataSourceAdapter(Protocol):
    async def get_channel(self, username: str) -> ChannelSnapshot: ...
    async def list_videos(self, username: str, limit: int) -> list[VideoRecord]: ...
    async def get_trends(self, niche: str) -> list[TrendSignal]: ...
    async def health_check(self) -> SourceHealth: ...
```

Quality gates:

- Collector failures must not crash the whole analysis without a clear error or fallback.
- Demo data must be labeled as demo data.
- Imported data must pass schema validation before storage.
- The system must not retry indefinitely when a source blocks requests.

### 4.4. Database and Vector Search Skill

**Owner:** Data & Backend Agent

Required capabilities:

- Supabase PostgreSQL schema design.
- SQL migrations stored in Git; manual Dashboard changes must be captured as migrations.
- pgvector embeddings and cosine similarity.
- Supabase Row Level Security, database roles, and safe use of anon, authenticated, and service-role credentials.
- Supabase Storage for exported reports and approved temporary files.
- Hybrid queries combining relational filters with semantic search.
- Data integrity, uniqueness, timestamps, and provenance.
- Formula and model versioning for reproducible scores.

Core tables:

- `channels`
- `videos`
- `transcripts`
- `video_features`
- `content_pillars`
- `voice_profiles`
- `trend_entities`
- `trend_snapshots`
- `trend_scores`
- `analysis_jobs`
- `idea_recommendations`
- `data_sources`

Quality gates:

- The Supabase service-role key must exist only in backend or worker environments.
- The frontend must not access sensitive tables directly with privileged credentials.
- Every video and trend record must have source and collection timestamp.
- Embeddings are created only from cleaned, validated text.
- Scores must store `formula_version`.
- Schema changes require migrations and tests.

### 4.5. Backend Engineering Skill

**Owner:** Data & Backend Agent

Required capabilities:

- FastAPI and Pydantic.
- REST API design.
- Background jobs with Redis and Celery, RQ, or Arq.
- Server-Sent Events with polling fallback.
- Structured error codes.
- Report export to Markdown or PDF.
- Latency logging per pipeline step.

Core endpoints:

```text
POST /api/analyses
GET  /api/analyses/{job_id}
GET  /api/analyses/{job_id}/events
GET  /api/analyses/{job_id}/report
GET  /api/trends?niche=...
POST /api/imports
GET  /api/analyses/{job_id}/export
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

Failure states include `failed`, `fallback_demo`, and `cancelled`.

### 4.6. Audio Processing and ASR Skill

**Owner:** ML / NLP Agent

Required capabilities:

- Audio-only download and low-bitrate handling.
- FFmpeg audio normalization.
- faster-whisper quantized int8 or a high-speed Whisper API.
- Vietnamese speech recognition.
- Parallel processing with bounded concurrency.
- ASR confidence handling.
- Temporary audio cleanup after transcription.

Quality gates:

- Measure ASR latency on 20 sample videos before choosing local or API processing.
- Do not store temporary audio longer than required.
- Mark videos with unclear or absent speech instead of fabricating transcripts.
- Preserve raw transcript separately from cleaned transcript.

### 4.7. Vietnamese NLP Skill

**Owner:** ML / NLP Agent

Required capabilities:

- Vietnamese text normalization.
- Teencode and slang normalization.
- Handling Vietnamese-English code-switching.
- Hook extraction from the first three seconds.
- CTA, format, tone, audience pain, and subject extraction.
- Caption, hashtag, and transcript fusion.
- Voice Profile construction from real channel examples.

Quality gates:

- Maintain a tested teencode normalization dictionary.
- Unit-test normalization on representative TikTok sentences.
- Do not let background music or ASR noise silently dominate topic classification.
- Keep representative examples for every extracted voice pattern.

### 4.8. Embedding and Channel DNA Skill

**Owner:** ML / NLP Agent

Required capabilities:

- Multilingual or Vietnamese-capable embeddings, such as BGE-M3 or an equivalent Vietnamese bi-encoder.
- Semantic similarity and centroid analysis.
- Taxonomy design for the three MVP niches.
- Constrained clustering for small samples.
- HDBSCAN and BERTopic evaluation.
- Content Pillar labeling with representative videos.
- Channel performance metrics and outlier detection.
- Confidence estimation for DNA results.

Critical rule:

> With only 15–20 videos, do not blindly use BERTopic as the primary clustering method. Use a hybrid approach: niche taxonomy + embeddings + constrained clustering + evidence-based LLM labeling. BERTopic/HDBSCAN may be evaluated or used on larger trend corpora.

Channel DNA output must include:

- 3–5 Content Pillars.
- Pillar share percentage.
- Pillar performance.
- Representative video IDs.
- Hook patterns.
- Voice Profile.
- DNA confidence.

### 4.9. Trend Analytics and Statistics Skill

**Owner:** Trend Analytics Agent

Required capabilities:

- Time-series snapshot design.
- Trend Velocity, Acceleration, Saturation, Creator Diversity, and Engagement Quality.
- Log transformation and percentile normalization within a niche.
- Trend lifecycle classification: Emerging, Rising, Peak, Declining.
- Trend-Fit scoring and explainability.
- Anti-Trend detection.
- Confidence estimation when snapshot history is limited.

Reference formulas:

```text
Trend Score =
  35% Velocity percentile
+ 20% Acceleration percentile
+ 20% Niche Relevance
+ 15% Creator Diversity
+ 10% Engagement Quality
- Saturation Penalty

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

Quality gates:

- A single scrape must not be presented as proof of velocity.
- Scores must expose component values and explanations.
- The system must not promise virality.
- Formula changes require a new `formula_version` and evaluation.

### 4.10. LLM, RAG, and Grounding Skill

**Owner:** LLM / RAG Agent

Required capabilities:

- Retrieval-Augmented Generation.
- Semantic retrieval over channel and trend data.
- Prompt chaining.
- Few-shot prompting using real hooks from the target channel.
- Structured output with Pydantic or JSON Schema.
- Temperature control for classification consistency.
- Citation validation and hallucination prevention.
- Cost-aware model selection.

Idea output must include:

- Title.
- Objective.
- Content Pillar ID.
- Trend ID.
- Audio ID when applicable.
- Hashtags.
- Three-second hook.
- Three-part outline.
- CTA.
- Production difficulty.
- Fit explanation.
- Risk notes.
- Evidence video IDs.

Critical grounding rules:

- The LLM may only use trend, audio, hashtag, and evidence IDs supplied by the system.
- The LLM must not invent metrics.
- Metrics displayed by the frontend must come from Supabase through the FastAPI backend, never from LLM-generated text.
- An idea that fails citation validation must be repaired once or rejected.

### 4.11. Frontend and Data Visualization Skill

**Owner:** Frontend / QA Agent

Required capabilities:

- React, Vite, TypeScript, and Tailwind CSS.
- Dashboard information architecture.
- Data visualization for Content Pillars, trend lifecycle, scores, and evidence.
- Pipeline progress through SSE or polling.
- Loading, empty, error, cache, and demo states.
- Accessible and readable interface design.
- Markdown/PDF report export integration.

Required product surfaces:

- Analysis Setup.
- Pipeline Progress.
- DNA Fingerprint.
- Trend Lifecycle Map.
- Idea Cards.
- Evidence Cards.
- Anti-Trend List.
- Report Export.

Quality gates:

- Show data source, collection time, and confidence.
- Clearly label cached and demo data.
- Do not hide uncertainty behind a single unexplained score.
- Verify the complete user flow from channel input to report export.

### 4.12. QA, Evaluation, DevOps, and Security Skill

**Owner:** Frontend / QA Agent with Orchestrator

Required capabilities:

- Unit, integration, API, pipeline, and UI testing.
- Evaluation dataset design and manual labeling.
- Automated Citation Audit.
- Blind review rubric design.
- Latency profiling.
- Failure simulation.
- Docker and environment management.
- Logging and observability.
- API cost limits.
- Secret management.
- Privacy and data-governance review.

Mandatory evaluation targets:

- Content Pillar accuracy at least 80% on 10 channels across 3 niches.
- Trend data updated within 24 hours.
- 100% cited audio and hashtag IDs traceable in the database across 50 generated scripts.
- Context and voice fit at least 4.0/5.0 in blind review.
- New channel analysis within 90 seconds.
- Cached channel response within 3 seconds.
- At least 90% topic-label consistency across repeated runs.

## 5. Standard Agent Workflow

Every agent must follow this workflow:

1. **Read context:** Read `context.md`, `Requirement.md`, and the relevant part of this file.
2. **Identify requirements:** List the requirement codes affected by the task.
3. **Inspect current state:** Read existing code, schema, tests, and documentation before changing anything.
4. **Plan the smallest complete change:** Define inputs, outputs, dependencies, risks, and tests.
5. **Implement:** Keep the change scoped and modular.
6. **Validate:** Run tests and inspect actual output.
7. **Document:** Update API, schema, formula, or context documentation when needed.
8. **Hand off:** Report completed work, evidence, remaining risks, and next steps.

## 6. Handoff Format

Every agent handoff must contain:

```markdown
## Task
What was requested.

## Requirement Codes
OBJ / RF / RN / RD / R codes affected.

## Completed
What was actually implemented or analyzed.

## Evidence
Tests, logs, screenshots, data, or document references.

## Not Completed
What remains unfinished or unverified.

## Risks and Decisions
Important risks, assumptions, and decisions needing approval.

## Next Step
The smallest next action.
```

## 7. Skills Not Required for MVP

The following skills are explicitly not mandatory for MVP and must not distract from the core pipeline:

- Computer Vision and frame-level video understanding.
- Automatic TikTok posting or account management.
- LLM fine-tuning.
- TikTok Shop or paid Ads analytics.
- Real-time scanning of every industry.
- Kubernetes-scale infrastructure.
- Native mobile development.
- Commenter-level profiling.

These may be reconsidered only through an approved scope change.

## 8. Definition of a Qualified Agent

An agent is qualified to work on TikPulse AI only when the agent can:

- Explain the difference between TikPulse AI and a generic idea chatbot.
- Identify the MVP scope and out-of-scope boundaries.
- Trace work to requirement codes.
- Protect grounding and evidence integrity.
- Test and report results honestly.
- Escalate data, scope, or architecture conflicts instead of hiding them.
