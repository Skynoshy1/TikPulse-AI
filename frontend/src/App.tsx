import { useState } from 'react';
import { createAnalysis, getAnalysisReport, getAnalysisStatus, getExportMarkdownUrl } from './api';
import type { AnalysisJobOut, AnalysisReport } from './types';

const DEMO_PRESETS = ['@khoailangthang', '@openai', '@duolingo'];

const DIFFICULTY_VI: Record<string, string> = {
  low: 'Dễ quay',
  medium: 'Trung bình',
  high: 'Cần đầu tư',
};

const REPORT_CACHE_KEY = 'tikpulse_last_report_v1';
const REPORT_CACHE_TTL_MS = 30 * 60 * 1000; // 30 minutes

function loadCachedReport(): { channelInput: string; report: AnalysisReport } | null {
  try {
    const raw = localStorage.getItem(REPORT_CACHE_KEY);
    if (!raw) return null;
    const parsed = JSON.parse(raw) as { savedAt: number; channelInput: string; report: AnalysisReport };
    if (!parsed?.savedAt || Date.now() - parsed.savedAt >= REPORT_CACHE_TTL_MS) {
      localStorage.removeItem(REPORT_CACHE_KEY);
      return null;
    }
    return { channelInput: parsed.channelInput, report: parsed.report };
  } catch {
    return null;
  }
}

export default function App() {
  const initialCache = loadCachedReport();
  const [channelInput, setChannelInput] = useState(initialCache?.channelInput ?? '@schannelvn');
  const [loading, setLoading] = useState(false);
  const [stepLabel, setStepLabel] = useState('');
  const [error, setError] = useState<string | null>(null);
  const [job, setJob] = useState<AnalysisJobOut | null>(null);
  const [report, setReport] = useState<AnalysisReport | null>(initialCache?.report ?? null);
  const [trendFilter, setTrendFilter] = useState<'all' | 'topic' | 'audio' | 'hashtag'>('all');

  async function handleAnalyze(e?: React.FormEvent, overrideInput?: string, forceRefresh = false) {
    if (e) e.preventDefault();
    const target = (overrideInput ?? channelInput).trim();
    if (!target) {
      setError('Vui lòng nhập TikTok ID (ví dụ @schannelvn) hoặc URL kênh.');
      return;
    }

    setLoading(true);
    setError(null);
    setReport(null);
    try {
      setStepLabel('Đang khởi tạo phiên phân tích...');
      let current = await createAnalysis(target, undefined, forceRefresh);
      setJob(current);

      const terminal = new Set(['completed', 'fallback_demo', 'failed', 'cancelled']);
      while (!terminal.has(current.status)) {
        setStepLabel(current.current_step || 'Đang xử lý dữ liệu kênh...');
        await new Promise((r) => setTimeout(r, 2000));
        current = await getAnalysisStatus(current.job_id);
        setJob({
          ...current,
          progress_pct: Math.min(current.progress_pct ?? 10, 90),
        });
      }

      if (current.status === 'failed' || current.status === 'cancelled') {
        throw new Error(current.error_message || 'Không thể phân tích kênh này.');
      }

      setJob({ ...current, progress_pct: 94 });
      setStepLabel('Đang tạo gợi ý, video tham khảo và tải báo cáo...');
      const rep = await getAnalysisReport(current.job_id);
      setJob({ ...current, progress_pct: 100 });
      setReport(rep);
      try {
        localStorage.setItem(
          REPORT_CACHE_KEY,
          JSON.stringify({ savedAt: Date.now(), channelInput: target, report: rep }),
        );
      } catch {
        // Ignore storage quota errors
      }
    } catch (err) {
      const msg = err instanceof Error ? err.message : 'Không thể kết nối tới máy chủ.';
      if (msg.includes('Failed to fetch') || msg.includes('NetworkError')) {
        setError('Máy chủ phân tích hiện không phản hồi. Vui lòng kiểm tra kết nối hoặc thử lại sau.');
      } else {
        setError(msg);
      }
    } finally {
      setLoading(false);
      setStepLabel('');
    }
  }

  const filteredTrends = (report?.trends || []).filter((t) => {
    if (trendFilter === 'all') return true;
    return (t.trend_type || 'topic') === trendFilter;
  });

  const sameTopicRefs = (report?.reference_videos || []).filter(
    (rv) => rv.reference_group !== 'off_topic_craft',
  );
  const offTopicRefs = (report?.reference_videos || []).filter(
    (rv) => rv.reference_group === 'off_topic_craft',
  );

  return (
    <div className="relative min-h-screen bg-[#071A3A] text-[#F4F7FB]">
      {/* Ambient Grid & Soft Top Glow */}
      <div className="pointer-events-none fixed inset-0 z-0 cyber-grid" />
      <div className="pointer-events-none fixed -top-40 left-1/2 z-0 h-[380px] w-[720px] -translate-x-1/2 rounded-full bg-[#1266C5]/20 blur-[120px]" />

      {/* Floating Glass Pill Navbar */}
      <header className="fixed inset-x-0 top-4 z-40 px-4">
        <nav className="mx-auto flex max-w-5xl items-center justify-between rounded-full border border-white/[0.09] bg-[#0B1D3D]/85 px-4 py-2.5 shadow-[0_8px_32px_rgba(0,0,0,0.45)] backdrop-blur-xl sm:px-6">
          <a href="#top" className="flex items-center gap-2.5">
            <span className="flex h-8 w-8 items-center justify-center rounded-full bg-[#D7FF3F] font-display text-xs font-extrabold text-[#071A3A]">
              TP
            </span>
            <span className="font-display text-sm font-bold tracking-tight text-[#F4F7FB]">
              TikPulse AI
            </span>
          </a>

          <div className="hidden items-center gap-1 font-display text-xs font-medium md:flex">
            <a href="#top" className="rounded-full px-3.5 py-1.5 text-[#F4F7FB]/75 transition hover:bg-white/[0.06] hover:text-[#F4F7FB]">
              <span className="mr-1 text-[#D7FF3F]">01.</span>Phân tích
            </a>
            <a href="#videos" className="rounded-full px-3.5 py-1.5 text-[#F4F7FB]/75 transition hover:bg-white/[0.06] hover:text-[#F4F7FB]">
              <span className="mr-1 text-[#D7FF3F]">02.</span>Video
            </a>
            <a href="#trends" className="rounded-full px-3.5 py-1.5 text-[#F4F7FB]/75 transition hover:bg-white/[0.06] hover:text-[#F4F7FB]">
              <span className="mr-1 text-[#D7FF3F]">03.</span>Trend
            </a>
            <a href="#ideas" className="rounded-full px-3.5 py-1.5 text-[#F4F7FB]/75 transition hover:bg-white/[0.06] hover:text-[#F4F7FB]">
              <span className="mr-1 text-[#D7FF3F]">04.</span>Ý tưởng
            </a>
          </div>

          <div className="flex items-center gap-2">
            {report ? (
              <a
                href={getExportMarkdownUrl(report.job_id)}
                download
                className="rounded-full bg-[#D7FF3F]/15 px-4 py-1.5 font-display text-xs font-semibold text-[#D7FF3F] border border-[#D7FF3F]/30 transition hover:bg-[#D7FF3F] hover:text-[#071A3A]"
              >
                Tải báo cáo (.md)
              </a>
            ) : (
              <span className="hidden rounded-full border border-white/10 bg-white/[0.04] px-3 py-1 font-display text-[11px] text-[#F4F7FB]/65 sm:inline-block">
                Bản mẫu phân tích
              </span>
            )}
          </div>
        </nav>
      </header>

      <main id="top" className="relative z-10 mx-auto max-w-6xl space-y-8 px-4 pt-24 pb-16 sm:px-6">
        {/* Hero & Single-Input Form */}
        <section className="glass-card rounded-3xl p-6 shadow-2xl sm:p-8">
          <div className="mb-4 inline-flex items-center gap-2 rounded-full border border-white/10 bg-white/[0.04] px-3.5 py-1 text-xs text-[#F4F7FB]/80">
            <span className="h-2 w-2 rounded-full bg-emerald-400" />
            <span>Phân tích kênh TikTok công khai · Có video thật làm bằng chứng</span>
          </div>

          <h1 className="font-display text-3xl font-extrabold tracking-tight text-[#F4F7FB] sm:text-5xl sm:leading-[1.15]">
            Hiểu rõ kênh của bạn.{' '}
            <span className="font-accent-serif font-medium text-[#D7FF3F]">Bắt đúng trend</span> đáng quay.
          </h1>
          <p className="mt-3 max-w-2xl text-sm leading-relaxed text-[#F4F7FB]/75 sm:text-base">
            Nhập TikTok ID hoặc đường dẫn kênh, hệ thống sẽ nghe lời thoại video thật, nhận diện ngách và gợi ý video tham khảo kèm kịch bản phù hợp.
          </p>

          <form onSubmit={(e) => handleAnalyze(e)} className="mt-6 flex flex-col gap-3 sm:flex-row">
            <input
              type="text"
              value={channelInput}
              onChange={(e) => setChannelInput(e.target.value)}
              placeholder="Ví dụ: @schannelvn hoặc https://www.tiktok.com/@schannelvn"
              className="flex-1 rounded-2xl border border-white/15 bg-[#071A3A]/90 px-4 py-3.5 text-base text-[#F4F7FB] placeholder-[#F4F7FB]/40 focus:border-[#D7FF3F] focus:outline-none"
            />
            <button
              type="submit"
              disabled={loading}
              className="rounded-2xl bg-[#D7FF3F] px-7 py-3.5 font-display text-base font-bold text-[#071A3A] shadow-[0_0_24px_rgba(215,255,63,0.25)] transition hover:brightness-95 disabled:opacity-60"
            >
              {loading ? 'Đang phân tích...' : 'Phân tích kênh'}
            </button>
          </form>

          <div className="mt-4 flex flex-wrap items-center gap-2 text-xs text-[#F4F7FB]/70">
            <span>Thử nhanh:</span>
            {DEMO_PRESETS.map((preset) => (
              <button
                key={preset}
                type="button"
                disabled={loading}
                onClick={() => {
                  setChannelInput(preset);
                  void handleAnalyze(undefined, preset);
                }}
                className="rounded-full border border-white/10 bg-white/[0.04] px-3.5 py-1.5 font-medium text-[#F4F7FB] transition hover:border-[#D7FF3F]/50 hover:text-[#D7FF3F]"
              >
                {preset}
              </button>
            ))}
          </div>

          {loading && (
            <div className="mt-6 rounded-2xl border border-[#D7FF3F]/30 bg-[#071A3A]/85 p-4">
              <div className="flex items-center justify-between text-sm font-medium">
                <span className="text-[#D7FF3F]">{stepLabel || 'Đang xử lý...'}</span>
                <span className="text-[#F4F7FB]/80">{job?.progress_pct ?? 10}%</span>
              </div>
              <div className="mt-2.5 h-2 w-full overflow-hidden rounded-full bg-[#10233F]">
                <div
                  className="h-full bg-[#D7FF3F] transition-all duration-500"
                  style={{ width: `${job?.progress_pct ?? 10}%` }}
                />
              </div>
            </div>
          )}
        </section>

        {/* Friendly Error */}
        {error && (
          <section className="rounded-2xl border border-rose-500/40 bg-rose-950/40 p-5 text-sm text-rose-100">
            <div className="flex flex-col justify-between gap-3 sm:flex-row sm:items-center">
              <div>
                <p className="font-semibold text-rose-200">Không thể hoàn tất phân tích</p>
                <p className="mt-1 text-rose-100/90">{error}</p>
              </div>
              <button
                type="button"
                onClick={() => void handleAnalyze()}
                className="self-start rounded-xl bg-white/10 px-4 py-2 text-xs font-semibold text-white hover:bg-white/20"
              >
                Thử lại
              </button>
            </div>
          </section>
        )}

        {/* Report Content */}
        {report && (
          <div className="space-y-8">
            {/* 01 — Channel Confirmation Card */}
            <section className="glass-card rounded-3xl p-6 sm:p-8">
              <div className="flex flex-col justify-between gap-4 border-b border-white/10 pb-5 sm:flex-row sm:items-center">
                <div className="flex items-center gap-4">
                  {report.channel.avatar_url ? (
                    <img
                      src={report.channel.avatar_url}
                      alt={report.channel.username}
                      className="h-14 w-14 rounded-2xl border border-white/15 object-cover"
                    />
                  ) : (
                    <div className="flex h-14 w-14 items-center justify-center rounded-2xl bg-[#1266C5]/40 font-display text-xl font-bold text-[#D7FF3F]">
                      {report.channel.username.slice(0, 2).toUpperCase()}
                    </div>
                  )}
                  <div>
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="font-display text-xs font-semibold text-[#D7FF3F]">01 — Xác nhận kênh</span>
                    </div>
                    <h2 className="font-display text-2xl font-bold text-[#F4F7FB]">
                      {report.channel.display_name || `@${report.channel.username}`}
                    </h2>
                    <div className="mt-1 flex flex-wrap items-center gap-2 text-xs text-[#F4F7FB]/70">
                      <span>@{report.channel.username}</span>
                      <span>·</span>
                      <span className="rounded-full bg-[#1266C5]/30 px-2.5 py-0.5 font-medium text-[#F4F7FB]">
                        {report.detected_niche_label || report.channel.niche}
                      </span>
                      <span className="rounded-full bg-white/[0.06] px-2.5 py-0.5">
                        {report.is_demo ? 'Dữ liệu mẫu' : 'Dữ liệu thực tế'}
                      </span>
                    </div>
                  </div>
                </div>

                <div className="flex flex-wrap items-center gap-2">
                  <a
                    href={`https://www.tiktok.com/@${report.channel.username}`}
                    target="_blank"
                    rel="noreferrer"
                    className="rounded-xl border border-white/15 bg-white/[0.04] px-4 py-2 text-xs font-semibold text-[#F4F7FB] transition hover:border-[#D7FF3F]/50 hover:text-[#D7FF3F]"
                  >
                    Mở kênh TikTok →
                  </a>
                  <button
                    type="button"
                    disabled={loading}
                    onClick={() => void handleAnalyze(undefined, `@${report.channel.username}`, true)}
                    className="rounded-xl bg-[#D7FF3F] px-4 py-2 font-display text-xs font-bold text-[#071A3A] transition hover:brightness-95"
                  >
                    Phân tích lại
                  </button>
                </div>
              </div>

              <div className="mt-5 grid grid-cols-2 gap-4 sm:grid-cols-4">
                {report.channel.follower_count != null && (
                  <div className="rounded-2xl border border-white/[0.06] bg-[#071A3A]/75 p-4">
                    <p className="text-xs text-[#F4F7FB]/60">Người theo dõi</p>
                    <p className="mt-1 font-display text-lg font-bold text-[#F4F7FB]">
                      {report.channel.follower_count.toLocaleString('vi-VN')}
                    </p>
                  </div>
                )}
                <div className="rounded-2xl border border-white/[0.06] bg-[#071A3A]/75 p-4">
                  <p className="text-xs text-[#F4F7FB]/60">Video đã phân tích</p>
                  <p className="mt-1 font-display text-lg font-bold text-[#D7FF3F]">
                    {report.analyzed_videos?.length ?? report.channel_summary?.video_count ?? 0}
                  </p>
                </div>
                {report.channel_summary?.total_likes != null && (
                  <div className="rounded-2xl border border-white/[0.06] bg-[#071A3A]/75 p-4">
                    <p className="text-xs text-[#F4F7FB]/60">Tổng lượt thích</p>
                    <p className="mt-1 font-display text-lg font-bold text-[#F4F7FB]">
                      {report.channel_summary.total_likes.toLocaleString('vi-VN')}
                    </p>
                  </div>
                )}
                {report.channel_summary?.avg_engagement_pct != null && (
                  <div className="rounded-2xl border border-white/[0.06] bg-[#071A3A]/75 p-4">
                    <p className="text-xs text-[#F4F7FB]/60">Tương tác trung bình</p>
                    <p className="mt-1 font-display text-lg font-bold text-[#D7FF3F]">
                      {`${report.channel_summary.avg_engagement_pct}%`}
                    </p>
                  </div>
                )}
              </div>

              {/* 1. Xác định chung & 2. Vấn đề + Giải pháp */}
              {report.channel_diagnosis ? (
                <div className="mt-6 space-y-5">
                  <div className="rounded-2xl border border-white/[0.08] bg-[#071A3A]/75 p-5">
                    <h3 className="font-display text-xs font-semibold uppercase tracking-wider text-[#D7FF3F]">
                      1/ Xác định chung về kênh
                    </h3>
                    <p className="mt-2 text-sm leading-relaxed text-[#F4F7FB]/90">
                      Kênh của bạn tập trung chủ yếu vào{' '}
                      <span className="rounded-md bg-[#D7FF3F]/15 px-2 py-0.5 font-semibold text-[#D7FF3F]">
                        {report.channel_diagnosis.main_topic}
                      </span>
                      . Tệp người xem chủ yếu là {report.channel_diagnosis.target_audience}.{' '}
                      {report.channel_diagnosis.performance_assessment}
                    </p>
                  </div>

                  {(report.channel_diagnosis.problems.length > 0 ||
                    report.channel_diagnosis.solutions.length > 0) && (
                    <div className="grid gap-4 lg:grid-cols-2">
                      {report.channel_diagnosis.problems.length > 0 && (
                        <div className="rounded-2xl border border-amber-400/25 bg-[#071A3A]/75 p-5">
                          <h3 className="font-display text-xs font-semibold uppercase tracking-wider text-amber-300">
                            2/ Vấn đề cần cải thiện
                          </h3>
                          <ul className="mt-3 space-y-2 text-sm text-[#F4F7FB]/85">
                            {report.channel_diagnosis.problems.map((prob, idx) => (
                              <li key={idx} className="flex gap-2">
                                <span className="font-bold text-amber-300">{idx + 1}.</span>
                                <span>{prob}</span>
                              </li>
                            ))}
                          </ul>
                        </div>
                      )}

                      {report.channel_diagnosis.solutions.length > 0 && (
                        <div className="rounded-2xl border border-[#D7FF3F]/25 bg-[#071A3A]/75 p-5">
                          <h3 className="font-display text-xs font-semibold uppercase tracking-wider text-[#D7FF3F]">
                            Giải pháp đề xuất
                          </h3>
                          <div className="mt-3 space-y-3">
                            {report.channel_diagnosis.solutions.map((sol, idx) => (
                              <div key={idx} className="rounded-xl border border-white/[0.06] bg-[#10233F]/70 p-3 text-xs">
                                <p className="font-display font-bold text-[#D7FF3F]">
                                  {idx + 1}. {sol.problem_title}
                                </p>
                                <p className="mt-1 text-[#F4F7FB]/90">{sol.suggestion}</p>
                                {sol.why_it_helps && (
                                  <p className="mt-1 text-[#F4F7FB]/75">{sol.why_it_helps}</p>
                                )}
                                {sol.evidence_text && (
                                  <p className="mt-1.5 text-[#D7FF3F]/90">
                                    <strong>Bằng chứng:</strong> {sol.evidence_text}
                                  </p>
                                )}
                              </div>
                            ))}
                          </div>
                        </div>
                      )}
                    </div>
                  )}
                </div>
              ) : (
                report.channel_summary?.style_summary && (
                  <p className="mt-4 text-sm text-[#F4F7FB]/85">
                    <strong className="text-[#F4F7FB]">Phong cách kênh:</strong> {report.channel_summary.style_summary}
                  </p>
                )
              )}
            </section>

            {/* 02 — Analyzed Videos (Visual Thumbnail Grid) */}
            {report.analyzed_videos && report.analyzed_videos.length > 0 && (
              <section id="videos" className="glass-card rounded-3xl p-6 sm:p-8">
                <div className="mb-5">
                  <span className="font-display text-xs font-semibold text-[#D7FF3F]">02 — Bằng chứng nội dung</span>
                  <h2 className="mt-1 font-display text-xl font-bold text-[#F4F7FB]">
                    Video đã phân tích ({report.analyzed_videos.length} video thật)
                  </h2>
                </div>
                <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
                  {report.analyzed_videos.map((v) => (
                    <div
                      key={v.external_video_id}
                      className="flex flex-col justify-between overflow-hidden rounded-2xl border border-white/[0.08] bg-[#071A3A]/85 transition hover:border-[#D7FF3F]/40"
                    >
                      <div>
                        {v.thumbnail_url ? (
                          <div className="relative aspect-[16/10] w-full overflow-hidden bg-[#10233F]">
                            <img
                              src={v.thumbnail_url}
                              alt={v.caption || v.external_video_id}
                              className="h-full w-full object-cover"
                            />
                          </div>
                        ) : (
                          <div className="flex aspect-[16/10] w-full items-center justify-center bg-[#10233F] text-xs text-[#F4F7FB]/40">
                            Chưa có ảnh bìa
                          </div>
                        )}
                        <div className="p-4">
                          <p className="line-clamp-2 text-sm font-medium text-[#F4F7FB]">
                            {v.caption || `Video #${v.external_video_id}`}
                          </p>
                          <div className="mt-2 flex flex-wrap gap-2 text-xs text-[#F4F7FB]/60">
                            {v.published_at && (
                              <span>{new Date(v.published_at).toLocaleDateString('vi-VN')}</span>
                            )}
                            {v.views != null && <span>· {v.views.toLocaleString('vi-VN')} lượt xem</span>}
                            {v.likes != null && <span>· {v.likes.toLocaleString('vi-VN')} thích</span>}
                          </div>
                        </div>
                      </div>
                      <div className="flex items-center justify-between gap-2 border-t border-white/[0.06] px-4 py-3">
                        <span className="rounded-full bg-[#1266C5]/25 px-2.5 py-0.5 text-[11px] text-[#F4F7FB]/85">
                          {v.transcript_status_label}
                        </span>
                        <a
                          href={v.url}
                          target="_blank"
                          rel="noreferrer"
                          className="font-display text-xs font-semibold text-[#D7FF3F] hover:underline"
                        >
                          Mở video →
                        </a>
                      </div>
                    </div>
                  ))}
                </div>
              </section>
            )}

            {/* 03 — Real Reference Videos (Split Same-Topic vs Off-Topic Craft) */}
            <section className="glass-card rounded-3xl p-6 sm:p-8">
              <div className="mb-5">
                <span className="font-display text-xs font-semibold text-[#D7FF3F]">03 — Tham khảo thực tế</span>
                <h2 className="mt-1 font-display text-xl font-bold text-[#F4F7FB]">Video tham khảo thực tế</h2>
                <p className="mt-1 text-xs text-[#F4F7FB]/70">
                  {report.reference_discovery_note || 'Tìm tự động từ các kênh công khai (loại trừ kênh của bạn).'}
                </p>
              </div>

              {(!report.reference_videos || report.reference_videos.length === 0) ? (
                <p className="text-sm text-[#F4F7FB]/75">Chưa tìm được video tham khảo đủ tin cậy.</p>
              ) : (
                <div className="space-y-6">
                  {sameTopicRefs.length > 0 && (
                    <div className="space-y-3">
                      <h3 className="font-display text-xs font-semibold uppercase tracking-wider text-[#D7FF3F]">
                        Cùng chủ đề ({sameTopicRefs.length})
                      </h3>
                      <div className="grid gap-4 md:grid-cols-2">
                        {sameTopicRefs.map((rv) => (
                          <div
                            key={rv.external_video_id}
                            className="flex flex-col justify-between overflow-hidden rounded-2xl border border-white/[0.08] bg-[#071A3A]/85"
                          >
                            <div>
                              {rv.thumbnail_url ? (
                                <div className="aspect-[16/9] w-full overflow-hidden bg-[#10233F]">
                                  <img
                                    src={rv.thumbnail_url}
                                    alt={rv.caption || rv.external_video_id}
                                    className="h-full w-full object-cover"
                                  />
                                </div>
                              ) : (
                                <div className="flex aspect-[16/9] w-full items-center justify-center bg-[#10233F] text-xs text-[#F4F7FB]/40">
                                  Chưa có ảnh bìa
                                </div>
                              )}
                              <div className="p-4">
                                <div className="flex flex-wrap items-center justify-between gap-2">
                                  <span className="font-display text-sm font-bold text-[#F4F7FB]">@{rv.channel_username}</span>
                                  <span className="rounded-full bg-[#1266C5]/30 px-2.5 py-0.5 text-[11px] font-medium text-[#D7FF3F]">
                                    Cùng chủ đề
                                  </span>
                                </div>
                                {rv.caption && (
                                  <p className="mt-2 line-clamp-2 text-xs text-[#F4F7FB]/80">{rv.caption}</p>
                                )}
                                <div className="mt-2 flex flex-wrap gap-3 text-[11px] text-[#F4F7FB]/60">
                                  {rv.published_at && <span>{new Date(rv.published_at).toLocaleDateString('vi-VN')}</span>}
                                  {rv.views != null && <span>{rv.views.toLocaleString('vi-VN')} lượt xem</span>}
                                  {rv.likes != null && <span>{rv.likes.toLocaleString('vi-VN')} thích</span>}
                                </div>
                                {rv.why_selected && (
                                  <p className="mt-3 text-xs text-[#F4F7FB]/85">
                                    <strong className="text-[#D7FF3F]">Vì sao chọn:</strong> {rv.why_selected}
                                  </p>
                                )}
                                {rv.how_to_adapt && (
                                  <p className="mt-1.5 text-xs text-[#F4F7FB]/85">
                                    <strong className="text-[#D7FF3F]">Cách làm lại:</strong> {rv.how_to_adapt}
                                  </p>
                                )}
                              </div>
                            </div>
                            <div className="border-t border-white/[0.06] px-4 py-3">
                              <a
                                href={rv.url}
                                target="_blank"
                                rel="noreferrer"
                                className="inline-block w-full rounded-xl bg-[#D7FF3F] py-2 text-center font-display text-xs font-bold text-[#071A3A] transition hover:brightness-95"
                              >
                                Mở video gốc trên TikTok →
                              </a>
                            </div>
                          </div>
                        ))}
                      </div>
                    </div>
                  )}

                  {offTopicRefs.length > 0 && (
                    <div className="space-y-3">
                      <h3 className="font-display text-xs font-semibold uppercase tracking-wider text-amber-300">
                        Ngoài chủ đề · Chỉ học cách quay dựng ({offTopicRefs.length})
                      </h3>
                      <div className="grid gap-4 md:grid-cols-2">
                        {offTopicRefs.map((rv) => (
                          <div
                            key={rv.external_video_id}
                            className="flex flex-col justify-between overflow-hidden rounded-2xl border border-amber-400/25 bg-[#071A3A]/85"
                          >
                            <div>
                              {rv.thumbnail_url ? (
                                <div className="aspect-[16/9] w-full overflow-hidden bg-[#10233F]">
                                  <img
                                    src={rv.thumbnail_url}
                                    alt={rv.caption || rv.external_video_id}
                                    className="h-full w-full object-cover"
                                  />
                                </div>
                              ) : (
                                <div className="flex aspect-[16/9] w-full items-center justify-center bg-[#10233F] text-xs text-[#F4F7FB]/40">
                                  Chưa có ảnh bìa
                                </div>
                              )}
                              <div className="p-4">
                                <div className="flex flex-wrap items-center justify-between gap-2">
                                  <span className="font-display text-sm font-bold text-[#F4F7FB]">@{rv.channel_username}</span>
                                  <span className="rounded-full bg-amber-500/20 px-2.5 py-0.5 text-[11px] font-medium text-amber-300">
                                    Chỉ học cách quay dựng
                                  </span>
                                </div>
                                {rv.caption && (
                                  <p className="mt-2 line-clamp-2 text-xs text-[#F4F7FB]/80">{rv.caption}</p>
                                )}
                                <div className="mt-2 flex flex-wrap gap-3 text-[11px] text-[#F4F7FB]/60">
                                  {rv.published_at && <span>{new Date(rv.published_at).toLocaleDateString('vi-VN')}</span>}
                                  {rv.views != null && <span>{rv.views.toLocaleString('vi-VN')} lượt xem</span>}
                                </div>
                                {rv.what_to_learn && (
                                  <p className="mt-3 text-xs text-[#F4F7FB]/85">
                                    <strong className="text-amber-300">Nên học:</strong> {rv.what_to_learn}
                                  </p>
                                )}
                                {rv.how_to_adapt && (
                                  <p className="mt-1.5 text-xs text-[#F4F7FB]/85">
                                    <strong className="text-amber-300">Áp dụng cho kênh:</strong> {rv.how_to_adapt}
                                  </p>
                                )}
                              </div>
                            </div>
                            <div className="border-t border-white/[0.06] px-4 py-3">
                              <a
                                href={rv.url}
                                target="_blank"
                                rel="noreferrer"
                                className="inline-block w-full rounded-xl border border-amber-400/40 bg-amber-500/15 py-2 text-center font-display text-xs font-bold text-amber-200 transition hover:bg-amber-500/25"
                              >
                                Mở video gốc trên TikTok →
                              </a>
                            </div>
                          </div>
                        ))}
                      </div>
                    </div>
                  )}
                </div>
              )}
            </section>

            {/* 04 — Trend & Music Ranking */}
            <section id="trends" className="glass-card rounded-3xl p-6 sm:p-8">
              <div className="mb-5 flex flex-col justify-between gap-3 sm:flex-row sm:items-center">
                <div>
                  <span className="font-display text-xs font-semibold text-[#D7FF3F]">04 — Xu hướng ngách</span>
                  <h2 className="mt-1 font-display text-xl font-bold text-[#F4F7FB]">Trend &amp; Âm nhạc phù hợp</h2>
                </div>
                {(() => {
                  const availableTabs = [
                    { key: 'all', label: 'Tất cả' },
                    { key: 'topic', label: 'Trend nội dung' },
                    { key: 'audio', label: 'Âm nhạc' },
                    { key: 'hashtag', label: 'Hashtag' },
                  ].filter(
                    (tab) =>
                      tab.key === 'all' ||
                      (report?.trends || []).some((t) => (t.trend_type || 'topic') === tab.key),
                  );
                  if (availableTabs.length <= 2) return null;
                  return (
                    <div className="flex flex-wrap gap-2 text-xs">
                      {availableTabs.map((tab) => (
                        <button
                          key={tab.key}
                          type="button"
                          onClick={() => setTrendFilter(tab.key as typeof trendFilter)}
                          className={`rounded-full px-3.5 py-1.5 font-display font-semibold transition ${
                            trendFilter === tab.key
                              ? 'bg-[#D7FF3F] text-[#071A3A]'
                              : 'border border-white/10 bg-white/[0.04] text-[#F4F7FB]/80 hover:text-white'
                          }`}
                        >
                          {tab.label}
                        </button>
                      ))}
                    </div>
                  );
                })()}
              </div>

              {filteredTrends.length === 0 ? (
                <p className="text-sm text-[#F4F7FB]/70">Chưa có dữ liệu trend phù hợp.</p>
              ) : (
                <div className="space-y-4">
                  {filteredTrends.slice(0, 5).map((t, idx) => (
                    <div key={t.trend_id} className="rounded-2xl border border-white/[0.08] bg-[#071A3A]/85 p-5">
                      <div className="flex flex-wrap items-center justify-between gap-2">
                        <div className="flex items-center gap-2.5">
                          <span className="rounded-lg bg-[#D7FF3F] px-2.5 py-0.5 font-display text-xs font-extrabold text-[#071A3A]">
                            #{idx + 1}
                          </span>
                          <h3 className="font-display text-base font-bold text-[#F4F7FB]">
                            {t.short_title || t.trend_name}
                          </h3>
                        </div>
                        <div className="flex items-center gap-2 text-xs">
                          <span className="rounded-full bg-[#1266C5]/30 px-2.5 py-0.5 text-[#F4F7FB]">
                            {t.lifecycle_label || 'Đang lên'}
                          </span>
                          <span className="rounded-full bg-[#D7FF3F]/15 px-2.5 py-0.5 text-[#D7FF3F]">
                            {t.fit_label || 'Có thể thử'}
                          </span>
                        </div>
                      </div>

                      <div className="mt-4 grid gap-3 text-sm sm:grid-cols-2">
                        <div>
                          <p className="font-display text-xs font-semibold uppercase text-[#D7FF3F]">Trend này là gì</p>
                          <p className="mt-1 text-xs text-[#F4F7FB]/85">{t.what_it_is || 'Chưa đủ dữ liệu'}</p>
                        </div>
                        <div>
                          <p className="font-display text-xs font-semibold uppercase text-[#D7FF3F]">Vì sao hợp với kênh</p>
                          <p className="mt-1 text-xs text-[#F4F7FB]/85">{t.why_it_fits || 'Chưa đủ dữ liệu'}</p>
                        </div>
                        <div>
                          <p className="font-display text-xs font-semibold uppercase text-[#D7FF3F]">Cách quay gợi ý</p>
                          <p className="mt-1 text-xs text-[#F4F7FB]/85">{t.how_to_film || 'Chưa đủ dữ liệu'}</p>
                        </div>
                        <div>
                          <p className="font-display text-xs font-semibold uppercase text-[#D7FF3F]">Điểm nhấn</p>
                          <p className="mt-1 text-xs text-[#F4F7FB]/85">{t.highlight_tip || 'Chưa đủ dữ liệu'}</p>
                        </div>
                      </div>

                      {t.source_url && (
                        <div className="mt-3 flex justify-end">
                          <a
                            href={t.source_url}
                            target="_blank"
                            rel="noreferrer"
                            className="rounded-xl border border-white/10 bg-white/[0.04] px-3 py-1.5 font-display text-xs font-semibold text-[#D7FF3F] hover:border-[#D7FF3F]/50"
                          >
                            Xem video gốc →
                          </a>
                        </div>
                      )}
                    </div>
                  ))}
                </div>
              )}

              {report.anti_trends.length > 0 && (
                <div className="mt-6 rounded-2xl border border-rose-500/30 bg-rose-950/25 p-4">
                  <h3 className="font-display text-sm font-bold text-rose-300">Nên tránh (không hợp kênh hoặc đã bão hòa)</h3>
                  <ul className="mt-2 space-y-1.5 text-xs text-rose-100/85">
                    {report.anti_trends.slice(0, 3).map((at) => (
                      <li key={at.trend_id}>
                        <strong>{at.short_title || at.trend_name}:</strong> {at.anti_trend_reason || at.caution_note}
                      </li>
                    ))}
                  </ul>
                </div>
              )}
            </section>

            {/* 05 — Video Ideas */}
            <section id="ideas" className="glass-card rounded-3xl p-6 sm:p-8">
              <div className="mb-5">
                <span className="font-display text-xs font-semibold text-[#D7FF3F]">05 — Kịch bản gợi ý</span>
                <h2 className="mt-1 font-display text-xl font-bold text-[#F4F7FB]">Ý tưởng video đề xuất</h2>
              </div>

              <div className="space-y-4">
                {report.ideas.map((idea, idx) => (
                  <div key={idx} className="rounded-2xl border border-white/[0.08] bg-[#071A3A]/85 p-5">
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <h3 className="font-display text-base font-bold text-[#D7FF3F]">
                        Ý tưởng #{idx + 1}: {idea.title}
                      </h3>
                      <span className="rounded-full bg-[#1266C5]/30 px-3 py-0.5 text-xs text-[#F4F7FB]">
                        {DIFFICULTY_VI[idea.production_difficulty] || idea.production_difficulty}
                      </span>
                    </div>

                    <div className="mt-3 rounded-xl border border-[#D7FF3F]/20 bg-[#10233F] p-3 text-sm">
                      <strong className="text-[#D7FF3F]">Câu mở đầu 3 giây:</strong>{' '}
                      <span className="text-[#F4F7FB]">{idea.hook_3s}</span>
                    </div>

                    <div className="mt-3 text-sm text-[#F4F7FB]/85">
                      <strong className="text-[#F4F7FB]">Các cảnh quay:</strong>
                      <ol className="mt-1.5 list-inside list-decimal space-y-1 text-xs">
                        {idea.outline.map((step, sIdx) => (
                          <li key={sIdx}>{step}</li>
                        ))}
                      </ol>
                    </div>

                    <div className="mt-3 flex flex-wrap gap-2 text-xs text-[#F4F7FB]/70">
                      {idea.audio_id && (() => {
                        const isOriginal =
                          idea.audio_id.toLowerCase().includes('original sound') ||
                          idea.audio_id.toLowerCase().includes('âm thanh gốc');
                        const evVideo = (report.analyzed_videos || []).find((v) =>
                          idea.evidence_video_ids?.includes(v.external_video_id),
                        );
                        const audioHref =
                          isOriginal && evVideo?.url
                            ? evVideo.url
                            : `https://www.tiktok.com/search?q=${encodeURIComponent(idea.audio_id)}`;
                        return (
                          <a
                            href={audioHref}
                            target="_blank"
                            rel="noreferrer"
                            className="inline-flex items-center gap-1 rounded-full border border-[#D7FF3F]/30 bg-[#D7FF3F]/10 px-2.5 py-0.5 font-medium text-[#D7FF3F] transition hover:bg-[#D7FF3F]/20"
                          >
                            Nghe nhạc: {idea.audio_id} ↗
                          </a>
                        );
                      })()}
                      {idea.hashtags.map((h) => (
                        <span key={h} className="rounded-full bg-[#1266C5]/25 px-2.5 py-0.5">
                          #{h.replace(/^#/, '')}
                        </span>
                      ))}
                    </div>
                  </div>
                ))}
              </div>
            </section>

            {/* Collapsible Technical Details */}
            <details className="rounded-2xl border border-white/10 bg-[#0B1D3D]/60 p-4 text-xs text-[#F4F7FB]/70">
              <summary className="cursor-pointer font-display font-semibold text-[#F4F7FB]/85">
                Chi tiết kỹ thuật (dành cho người dùng nâng cao)
              </summary>
              <div className="mt-3 space-y-1">
                <p>Job ID: {report.job_id}</p>
                <p>Nguồn dữ liệu: {report.data_source}</p>
                <p>Chế độ cache: {report.is_cached ? 'Đang dùng cache 24h' : 'Phân tích mới'}</p>
                {report.ideation_meta && <p>Ideation: {JSON.stringify(report.ideation_meta)}</p>}
              </div>
            </details>
          </div>
        )}
      </main>
    </div>
  );
}
