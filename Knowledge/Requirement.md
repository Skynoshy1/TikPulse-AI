# Requirement.md — TikPulse AI Agent Rules and Requirements

## 1. Purpose and Authority

This file is the mandatory operating rulebook for every agent working on TikPulse AI.

Agents must read this file together with:

- `context.md`
- `SKILL.md`

The detailed source documents are:

- Project Brief v1.1
- Requirement, Scope & Risk Specification v1.0
- Implementation Blueprint v1.0

If this file conflicts with a detailed source document, the agent must stop, report the conflict, and wait for a decision. The agent must not silently choose the easier interpretation.

## 2. Normative Language

- **MUST** means the rule is mandatory.
- **MUST NOT** means the action is prohibited.
- **SHOULD** means the rule is expected unless a documented reason justifies an exception.
- **MAY** means the action is optional.

## 3. Product Definition

TikPulse AI is a **Channel Intelligence & Trend-Fit Decision System** for TikTok.

The system MUST:

1. Analyze the DNA of a specific public TikTok channel.
2. Identify the channel's Content Pillars, effective formats, hook patterns, and voice.
3. Collect niche trend signals for hashtags, audio, topics, and content formats.
4. Calculate Trend Velocity and trend lifecycle.
5. Score how well each trend fits the target channel.
6. Generate 3–5 evidence-backed video ideas.
7. Explain why a trend should be used or avoided.

TikPulse AI MUST NOT be reduced to a generic chatbot that generates ideas from an unstructured prompt without channel data, trend data, and evidence validation.

## 4. MVP Scope

### 4.1. In scope

| Code | Requirement |
|---|---|
| InSC-1 | Web Dashboard accepts a TikTok `@username` or public profile URL, niche selection, and report viewing. |
| InSC-2 | Collect metadata and audio-only streams for 15–20 representative videos. |
| InSC-3 | Transcribe Vietnamese speech with Whisper and combine transcript with caption data. |
| InSC-4 | Build embeddings, identify Content Pillars, and calculate performance by topic, duration, and time pattern. |
| InSC-5 | Maintain trend data for three niches: Technology & AI; Education & Skills; Lifestyle & Review. |
| InSC-6 | Use vector search and LLM few-shot prompting to generate 3–5 ideas with hooks and outlines. |
| InSC-7 | Cache analysis history for 24 hours and export recommendations to Markdown or PDF. |

### 4.2. Out of scope

| Code | Excluded item | Rule |
|---|---|---|
| OuSC-1 | Computer Vision | Agents MUST NOT add frame extraction, object recognition, or facial-expression analysis to MVP. |
| OuSC-2 | Automatic posting and account management | Agents MUST NOT request posting permission or automate account actions. |
| OuSC-3 | Real-time scanning of every industry | Agents MUST focus on the three approved niches. |
| OuSC-4 | TikTok Shop and paid Ads analytics | Agents MUST NOT use private GMV or advertising performance data in MVP. |
| OuSC-5 | LLM fine-tuning | Agents MUST use RAG, vector search, structured prompting, and validation instead of training new model weights. |

Any out-of-scope feature requires an explicit approved scope change before implementation.

## 5. Measurable Objectives

| Code | Objective | Acceptance threshold | Verification |
|---|---|---|---|
| OBJ-1 | Extract Content Pillars from a public channel | Topic accuracy at least 80% against human labels | 10 channels across 3 niches, 20 videos per channel |
| OBJ-2 | Collect niche trends and calculate Trend Velocity | Trend data updated within 24 hours; identify Top 10 Emerging signals | Compare with TikTok Creative Center |
| OBJ-3 | Generate ideas grounded in real stored trend data | 100% cited audio and hashtag IDs traceable in DB | Automated Citation Audit on 50 scripts |
| OBJ-4 | Preserve channel voice and hook style | Context and voice score at least 4.0/5.0 | Blind review with rubric |
| OBJ-5 | Deliver end-to-end web analysis | New channel within 90 seconds; cached channel within 3 seconds | Latency profiling across 20 runs |

Agents MUST NOT declare an objective complete without the corresponding verification evidence.

## 6. Functional Requirements

| Code | Requirement | Priority |
|---|---|---|
| RF-01 | Accept TikTok URL or `@username`; validate format, existence, and public status before starting the pipeline. | Must-have |
| RF-02 | Collect metadata for up to 20 recent or high-engagement videos and transcribe audio with Vietnamese ASR. | Must-have |
| RF-03 | Clean Vietnamese text, normalize teencode, remove noise, and combine caption, hashtags, and transcript before embedding. | Must-have |
| RF-04 | Cluster channel videos into 3–5 Content Pillars, label each pillar, and calculate share percentage. | Must-have |
| RF-05 | Calculate engagement rate, view distribution by duration, and the most effective Content Pillar. | Should-have |
| RF-06 | Collect niche trend data and score trends by interaction growth and audio/hashtag usage frequency. | Must-have |
| RF-07 | Use semantic search to match Content Pillars with suitable trend formats and audio. | Must-have |
| RF-08 | Generate 3–5 ideas with title, applied trend and original ID, three-second hook, three-part outline, background audio, and hashtags. | Must-have |
| RF-09 | Display pipeline progress by step. | Should-have |
| RF-10 | Provide safe fallback when live collection is blocked, with clear notification and Cached/Demo Channel support. | Must-have |

## 7. Non-Functional and Data Requirements

| Code | Requirement | Acceptance threshold |
|---|---|---|
| RN-01 | Use low-bitrate audio and asynchronous parallel processing. | New channel at most 90 seconds; cached channel at most 3 seconds |
| RN-02 | Ground LLM output in retrieved database records; prohibit invented audio or hashtag names. | 0% fabricated Audio/Hashtag IDs |
| RN-03 | Use structured JSON output and temperature at most 0.3 for topic classification. | At least 90% topic-label consistency across repeated runs |
| RN-04 | Separate Data Collector, AI/ML Processing Engine, and Frontend Dashboard. | Replacing the scraper must not require ML core changes |
| RD-01 | Store collection timestamp, embedding, and source metadata for every video and trend record in Supabase PostgreSQL with pgvector. | 100% records pass schema validation before indexing |

## 8. Constraints and Assumptions

| Code | Rule |
|---|---|
| C-01 | Agents MUST collect public metadata and public videos only. Agents MUST NOT store personally identifiable information from commenters. |
| C-02 | Infrastructure, embedding, and LLM API usage MUST remain within a personal development budget. Open-source and cost-efficient APIs are preferred. |
| A-01 | The target channel is public and has at least 5 videos with clear speech or descriptions. |
| A-02 | The primary language is Vietnamese, with common English technical terms allowed. |

If an assumption is false for a given channel, the system MUST report the limitation and lower confidence instead of fabricating a complete result.

## 9. Architecture Rules

1. The frontend MUST be React + Vite + TypeScript + Tailwind CSS unless an approved decision changes it.
2. The backend MUST use FastAPI for API orchestration.
3. Long-running analysis MUST run as an asynchronous job.
4. Supabase PostgreSQL with pgvector MUST be the primary structured and vector store.
5. Supabase schema changes MUST be captured as SQL migrations in Git. Agents MUST NOT rely only on manual changes in the Supabase Dashboard.
6. The Supabase service-role key MUST exist only in backend or worker environments and MUST NOT be exposed to the frontend.
7. Row Level Security MUST be enabled and reviewed for tables exposed through Supabase APIs.
8. The React frontend SHOULD access application data through FastAPI. Direct Supabase access from the frontend requires an approved design and least-privilege RLS policies.
9. Supabase Storage MAY store exported reports and approved temporary files. Temporary audio MUST still be deleted after ASR unless an approved retention rule says otherwise.
10. Data collection MUST go through a DataSourceAdapter interface.
11. Trend scores MUST be calculated from stored snapshots and versioned formulas.
12. LLM generation MUST use structured output and citation validation.
13. Cached and demo results MUST be visibly labeled.
14. Every pipeline step MUST emit status and timing information.
15. Secrets MUST be supplied through environment variables or a secret manager.

## 10. Data Rules

Agents MUST:

- Store source, external ID, and collection timestamp for collected records.
- Deduplicate videos and trends using stable identifiers.
- Preserve raw transcript separately from cleaned transcript.
- Store ASR model, embedding model, prompt version, and formula version where relevant.
- Mark missing fields and incomplete records explicitly.
- Delete temporary audio after ASR unless an approved retention rule says otherwise.
- Keep demo datasets separate from live-collected data.

Agents MUST NOT:

- Invent missing views, likes, comments, shares, audio IDs, or hashtag IDs.
- Present estimated trend velocity as measured velocity.
- Store commenter PII.
- Commit private datasets, credentials, or temporary audio to Git.
- Overwrite historical trend snapshots with newer values.

## 11. Algorithm Rules

### 11.1. Channel DNA

- The system MUST analyze 15–20 representative videos when available.
- Content Pillars MUST number from 3 to 5.
- Each pillar MUST have representative evidence videos.
- Small-sample clustering MUST use taxonomy, embeddings, and constrained clustering as the primary approach.
- BERTopic/HDBSCAN MAY be evaluated, but MUST NOT be assumed reliable for 15–20 documents without evidence.
- DNA output MUST include confidence.

### 11.2. Trend scoring

- Trend entities MUST include hashtag, audio, topic, and content format types.
- Trend Velocity MUST be based on time-series snapshots or a clearly labeled reconstruction from video publication dates.
- Scores SHOULD be normalized within the same niche.
- Lifecycle MUST be classified as Emerging, Rising, Peak, or Declining.
- Every score MUST expose components, confidence, and formula version.
- The system MUST NOT promise virality or guaranteed performance.

### 11.3. Trend-fit and anti-trend logic

- Trend strength and channel fit MUST be scored separately.
- Recommendations MUST explain fit using channel evidence.
- The system SHOULD provide an Anti-Trend List for hot but unsuitable, saturated, or risky trends.
- Brand-safety and production-feasibility risks MUST be visible to the user.

## 12. LLM and Grounding Rules

1. The LLM MUST receive only the channel evidence and trend records needed for the task.
2. The LLM MUST return structured JSON matching the approved schema.
3. The LLM MUST use only supplied trend, audio, hashtag, and evidence IDs.
4. The LLM MUST NOT invent metrics.
5. Metrics displayed by the frontend MUST come from Supabase through the FastAPI backend, never from LLM-generated text.
6. Citation validation MUST run before recommendations are displayed.
7. Invalid output MAY be repaired once. If repair fails, the idea MUST be rejected.
8. Few-shot examples MUST come from real hooks or transcripts of the target channel.
9. Classification temperature MUST NOT exceed 0.3.
10. Prompt and model versions MUST be recorded for reproducibility.

## 13. Frontend Rules

The dashboard MUST show:

- Channel input and niche selection.
- Pipeline progress.
- Data source and collection time.
- Cache or demo status.
- DNA Fingerprint.
- Content Pillars and representative evidence.
- Trend Lifecycle Map or equivalent trend ranking.
- Trend-Fit explanation.
- Idea Cards and Evidence Cards.
- Anti-Trend List.
- Confidence indicators.
- Markdown/PDF export.

The frontend MUST NOT:

- Hide uncertainty behind one unexplained score.
- Present demo data as live data.
- Display fabricated metrics.
- Require the user to understand internal model or scraper details to interpret the report.

## 14. Testing and Acceptance Rules

Every change MUST include appropriate tests.

Minimum test categories:

- Unit tests for text normalization, scoring formulas, validators, and schema logic.
- Integration tests for collectors, database, jobs, and API endpoints.
- Pipeline tests using demo channels.
- Failure tests for blocked sources, private channels, missing videos, ASR timeout, and invalid LLM output.
- UI walkthrough for the complete analysis flow.
- Latency profiling for new and cached channels.
- Automated Citation Audit for generated ideas.
- Blind review for voice and context quality.

An agent MUST report:

- Tests run.
- Tests passed.
- Tests failed.
- Tests skipped or not run.
- Known limitations.

## 15. Risk Controls

| Code | Risk | Mandatory control |
|---|---|---|
| R-01 | TikTok blocks IP or changes structure | Adapter pattern, rate limiting, 24-hour cache, JSON/CSV import, demo fallback |
| R-02 | ASR latency exceeds 90 seconds | Low-bitrate audio, faster-whisper int8 or fast Whisper API, bounded parallelism, reduced sample fallback |
| R-03 | Vietnamese slang and background music corrupt transcripts | Caption + hashtag + transcript fusion, teencode dictionary, confidence handling |
| R-04 | LLM ideas are generic or off-tone | Voice Profile, real hook few-shot examples, tone selection, blind review |
| R-05 | API cost exceeds budget | Hard spending limit, caching, batch embedding, cost-efficient models, local models for tests |
| R-06 | Small-sample clustering is unstable | Taxonomy, constrained clustering, confidence, repeatability testing |
| R-07 | Trend Score creates false certainty | Confidence display, component explanation, no virality promise |
| R-08 | Audio storage creates cost or copyright risk | Temporary storage only, delete after ASR |
| R-09 | Model or prompt changes cause drift | Version recording and regression tests |

## 16. Change Control

An agent MUST request approval before:

- Expanding MVP scope.
- Adding an out-of-scope feature.
- Changing acceptance thresholds.
- Changing the three MVP niches.
- Changing core architecture or primary database.
- Changing scoring formula weights in a way that affects reported results.
- Collecting a new category of personal or private data.
- Increasing API spending limits.
- Removing a mandatory quality gate.

Small implementation details inside an approved design do not require separate approval.

## 17. Definition of Done

A task is done only when:

1. The implementation matches the requirement codes.
2. Relevant tests pass.
3. Actual output has been inspected.
4. Errors and fallback behavior have been considered.
5. Documentation is updated when behavior, schema, API, or formulas change.
6. No secrets or private data are committed.
7. Remaining limitations are reported honestly.
8. The handoff includes evidence and the next step.

## 18. Prohibited Agent Behavior

Agents MUST NOT:

- Claim work is complete without evidence.
- Invent data, metrics, IDs, test results, or user approval.
- Hide failed tests or incomplete work.
- Present demo or cached data as live data.
- Bypass grounding validation.
- Add out-of-scope features silently.
- Store or expose secrets.
- Collect private data or commenter PII.
- Promise viral performance.
- Modify unrelated files or overwrite another agent's work without coordination.
