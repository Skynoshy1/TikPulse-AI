import { useState } from 'react';
import { createAnalysis, getAnalysisReport, getAnalysisStatus, getExportMarkdownUrl } from './api';
import type { AnalysisJobOut, AnalysisReport } from './types';

const DEMO_PRESETS = ['@khoailangthang', '@openai', '@duolingo'];

const DIFFICULTY_VI: Record<string, string> = {
  low: 'Dễ quay',
  medium: 'Trung bình',
  high: 'Cần đầu tư',
};

export default function App() {
  const [channelInput, setChannelInput] = useState('@khoailangthang');
  const [loading, setLoading] = useState(false);
  const [stepLabel, setStepLabel] = useState('');
  const [error, setError] = useState<string | null>(null);
  const [job, setJob] = useState<AnalysisJobOut | null>(null);
  const [report, setReport] = useState<AnalysisReport | null>(null);
  const [trendFilter, setTrendFilter] = useState<'all' | 'topic' | 'audio' | 'hashtag'>('all');

  async function handleAnalyze(e?: React.FormEvent, overrideInput?: string, forceRefresh = false) {
    if (e) e.preventDefault();
    const target = (overrideInput ?? channelInput).trim();
    if (!target) {
      setError('Vui lòng nhập TikTok ID (ví dụ @khoailangthang) hoặc URL kênh.');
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
        setJob(current);
      }

      if (current.status === 'failed' || current.status === 'cancelled') {
        throw new Error(current.error_message || 'Không thể phân tích kênh này.');
      }

      setStepLabel('Đang tải báo cáo hoàn chỉnh...');
      const rep = await getAnalysisReport(current.job_id);
      setReport(rep);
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

  return (
    <div className="min-h-screen bg-[#071A3A] text-[#F4F7FB]">
      {/* Header */}
      <header className="border-b border-[#1266C5]/30 bg-[#071A3A]/90 backdrop-blur">
        <div className="mx-auto flex max-w-6xl items-center justify-between px-4 py-4 sm:px-6">
          <div className="flex items-center gap-3">
            <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-[#D7FF3F] font-black text-[#071A3A]">
              TP
            </div>
            <div>
              <span className="text-lg font-extrabold tracking-tight text-[#F4F7FB]">TikPulse AI</span>
              <p className="text-xs text-[#F4F7FB]/70">Trợ lý phân tích kênh &amp; bắt trend thông minh</p>
            </div>
          </div>
          {report && (
            <a
              href={getExportMarkdownUrl(report.job_id)}
              download
              className="rounded-xl bg-[#0B4F9C] px-4 py-2 text-sm font-semibold text-[#F4F7FB] transition hover:bg-[#1266C5]"
            >
              Tải báo cáo (.md)
            </a>
          )}
        </div>
      </header>

      <main className="mx-auto max-w-6xl space-y-8 px-4 py-8 sm:px-6">
        {/* Hero & Single-Input Form */}
        <section className="rounded-2xl border border-[#1266C5]/40 bg-gradient-to-br from-[#10233F] to-[#071A3A] p-6 shadow-xl sm:p-8">
          <h1 className="text-2xl font-extrabold tracking-tight text-[#F4F7FB] sm:text-3xl">
            Hiểu rõ kênh của bạn. Bắt đúng trend đáng quay.
          </h1>
          <p className="mt-2 max-w-2xl text-sm text-[#F4F7FB]/80">
            Chỉ cần nhập TikTok ID hoặc đường dẫn kênh, hệ thống sẽ tự nhận diện ngách, tóm tắt thế mạnh kênh và gợi ý
            kịch bản phù hợp nhất.
          </p>

          <form onSubmit={handleAnalyze} className="mt-6 flex flex-col gap-3 sm:flex-row">
            <input
              type="text"
              value={channelInput}
              onChange={(e) => setChannelInput(e.target.value)}
              placeholder="Nhập @username hoặc link kênh TikTok (vd: @khoailangthang)"
              className="flex-1 rounded-xl border border-[#1266C5]/50 bg-[#071A3A] px-4 py-3 text-base text-[#F4F7FB] placeholder-[#F4F7FB]/40 focus:border-[#D7FF3F] focus:outline-none"
              required
            />
            <button
              type="submit"
              disabled={loading}
              className="rounded-xl bg-[#D7FF3F] px-6 py-3 text-base font-bold text-[#071A3A] transition hover:brightness-95 disabled:opacity-60"
            >
              {loading ? 'Đang phân tích...' : 'Phân tích kênh'}
            </button>
          </form>

          <div className="mt-4 flex flex-wrap items-center gap-2 text-xs text-[#F4F7FB]/70">
            <span>Dùng thử nhanh với kênh mẫu:</span>
            {DEMO_PRESETS.map((preset) => (
              <button
                key={preset}
                type="button"
                onClick={() => {
                  setChannelInput(preset);
                  handleAnalyze(undefined, preset);
                }}
                className="rounded-full border border-[#1266C5]/50 bg-[#0B4F9C]/30 px-3 py-1 font-medium text-[#F4F7FB] transition hover:border-[#D7FF3F] hover:text-[#D7FF3F]"
              >
                {preset}
              </button>
            ))}
          </div>
        </section>

        {/* Loading State */}
        {loading && (
          <div className="rounded-2xl border border-[#1266C5]/40 bg-[#10233F] p-6 text-center">
            <div className="mx-auto mb-3 h-8 w-8 animate-spin rounded-full border-4 border-[#1266C5] border-t-[#D7FF3F]" />
            <p className="text-sm font-medium text-[#F4F7FB]">{stepLabel || 'Đang xử lý dữ liệu kênh...'}</p>
          </div>
        )}

        {/* Error State */}
        {error && (
          <div className="flex flex-col items-start justify-between gap-4 rounded-2xl border border-rose-500/40 bg-rose-950/40 p-5 sm:flex-row sm:items-center">
            <div>
              <h3 className="font-bold text-rose-200">Không thể hoàn tất phân tích</h3>
              <p className="mt-1 text-sm text-rose-200/80">{error}</p>
            </div>
            <button
              type="button"
              onClick={() => handleAnalyze()}
              className="shrink-0 rounded-xl bg-[#0B4F9C] px-4 py-2 text-sm font-semibold text-[#F4F7FB] hover:bg-[#1266C5]"
            >
              Thử lại
            </button>
          </div>
        )}

        {/* Demo vs Live Data Transparency Banner */}
        {report && (
          <div className="flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-[#1266C5]/50 bg-[#0B4F9C]/25 px-5 py-3 text-xs text-[#F4F7FB]/90">
            <div>
              {report.is_demo ? (
                <>
                  <strong className="text-[#D7FF3F]">Chế độ dữ liệu mẫu:</strong> Báo cáo đang sử dụng dữ liệu kênh và
                  trend mẫu trên hệ thống
                </>
              ) : (
                <>
                  <strong className="text-[#D7FF3F]">Dữ liệu thật từ TikTok:</strong> Đã thu thập và phân tích trực tiếp
                  {report.collected_at ? ` · Cập nhật: ${new Date(report.collected_at).toLocaleString('vi-VN')}` : ''}
                </>
              )}
            </div>
            <button
              type="button"
              onClick={() => handleAnalyze(undefined, `@${report.channel.username}`, true)}
              className="rounded-lg border border-[#1266C5] bg-[#071A3A] px-3 py-1 font-semibold text-[#F4F7FB] hover:border-[#D7FF3F] hover:text-[#D7FF3F]"
            >
              Phân tích lại
            </button>
          </div>
        )}

        {report && (
          <>
            {/* 1. Channel Confirmation Card */}
            <section className="rounded-2xl border border-[#1266C5]/40 bg-[#10233F] p-6">
              <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-center">
                <div className="flex items-center gap-4">
                  {report.channel.avatar_url ? (
                    <img
                      src={report.channel.avatar_url}
                      alt={report.channel.username}
                      className="h-14 w-14 shrink-0 rounded-2xl border border-[#D7FF3F]/40 object-cover"
                    />
                  ) : (
                    <div className="flex h-14 w-14 shrink-0 items-center justify-center rounded-2xl bg-[#0B4F9C] text-xl font-black text-[#D7FF3F]">
                      {report.channel.username.slice(0, 2).toUpperCase()}
                    </div>
                  )}
                  <div>
                    <h2 className="text-xl font-bold text-[#F4F7FB]">
                      {report.channel.display_name || `@${report.channel.username}`}
                    </h2>
                    <p className="text-sm text-[#F4F7FB]/70">@{report.channel.username}</p>
                  </div>
                </div>
                <div className="rounded-xl border border-[#D7FF3F]/40 bg-[#071A3A] px-4 py-2 text-sm">
                  Hệ thống nhận diện kênh thuộc nhóm{' '}
                  <strong className="text-[#D7FF3F]">{report.detected_niche_label || report.channel.niche}</strong>
                  {report.niche_confidence_label && (
                    <span className="ml-2 text-xs text-[#F4F7FB]/70">({report.niche_confidence_label})</span>
                  )}
                </div>
              </div>

              <div className="mt-4 rounded-xl border border-[#1266C5]/40 bg-[#071A3A] px-4 py-2.5 text-sm font-semibold text-[#F4F7FB]">
                Theo dữ liệu từ:{' '}
                <span className="text-[#D7FF3F]">
                  {report.channel_summary?.video_count ?? 15} video gần nhất
                </span>
              </div>

              <div className="mt-4 grid grid-cols-2 gap-4 sm:grid-cols-4">
                {report.channel.follower_count != null && (
                  <div className="rounded-xl bg-[#071A3A] p-4">
                    <p className="text-xs text-[#F4F7FB]/60">Người theo dõi</p>
                    <p className="mt-1 text-lg font-bold text-[#F4F7FB]">
                      {report.channel.follower_count.toLocaleString('vi-VN')}
                    </p>
                  </div>
                )}
                <div className="rounded-xl bg-[#071A3A] p-4">
                  <p className="text-xs text-[#F4F7FB]/60">Video đã phân tích</p>
                  <p className="mt-1 text-lg font-bold text-[#F4F7FB]">
                    {report.analyzed_videos?.length ?? report.channel_summary?.video_count ?? 0}
                  </p>
                </div>
                {report.channel_summary?.total_likes != null && (
                  <div className="rounded-xl bg-[#071A3A] p-4">
                    <p className="text-xs text-[#F4F7FB]/60">Tổng lượt thích</p>
                    <p className="mt-1 text-lg font-bold text-[#F4F7FB]">
                      {report.channel_summary.total_likes.toLocaleString('vi-VN')}
                    </p>
                  </div>
                )}
                {report.channel_summary?.avg_engagement_pct != null && (
                  <div className="rounded-xl bg-[#071A3A] p-4">
                    <p className="text-xs text-[#F4F7FB]/60">Tương tác trung bình</p>
                    <p className="mt-1 text-lg font-bold text-[#D7FF3F]">
                      {`${report.channel_summary.avg_engagement_pct}%`}
                    </p>
                  </div>
                )}
              </div>

              {report.channel_summary?.style_summary && (
                <p className="mt-4 text-sm text-[#F4F7FB]/85">
                  <strong>Phong cách kênh:</strong> {report.channel_summary.style_summary}
                </p>
              )}

              {/* Analyzed Videos Evidence */}
              {report.analyzed_videos && report.analyzed_videos.length > 0 && (
                <div className="mt-6">
                  <h3 className="mb-3 text-sm font-semibold uppercase tracking-wider text-[#F4F7FB]/70">
                    Video đã phân tích ({report.analyzed_videos.length} video thật)
                  </h3>
                  <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
                    {report.analyzed_videos.map((v) => (
                      <div
                        key={v.external_video_id}
                        className="flex flex-col justify-between rounded-xl border border-[#1266C5]/30 bg-[#071A3A] p-3"
                      >
                        <div className="flex gap-3">
                          {v.thumbnail_url ? (
                            <img
                              src={v.thumbnail_url}
                              alt={v.caption || v.external_video_id}
                              className="h-20 w-16 shrink-0 rounded-lg object-cover bg-[#10233F]"
                            />
                          ) : (
                            <div className="flex h-20 w-16 shrink-0 items-center justify-center rounded-lg bg-[#10233F] text-xs text-[#F4F7FB]/40">
                              Video
                            </div>
                          )}
                          <div className="min-w-0 flex-1">
                            <p className="line-clamp-2 text-xs font-medium text-[#F4F7FB]">
                              {v.caption || `Video #${v.external_video_id}`}
                            </p>
                            <div className="mt-1.5 flex flex-wrap gap-2 text-[11px] text-[#F4F7FB]/60">
                              {v.published_at && (
                                <span>{new Date(v.published_at).toLocaleDateString('vi-VN')}</span>
                              )}
                              {v.views != null && <span>{v.views.toLocaleString('vi-VN')} lượt xem</span>}
                              {v.likes != null && <span>{v.likes.toLocaleString('vi-VN')} thích</span>}
                            </div>
                          </div>
                        </div>
                        <div className="mt-2.5 flex items-center justify-between gap-2 border-t border-[#1266C5]/20 pt-2">
                          <span className="rounded-md bg-[#1266C5]/20 px-2 py-0.5 text-[11px] text-[#F4F7FB]/80">
                            {v.transcript_status_label}
                          </span>
                          <a
                            href={v.url}
                            target="_blank"
                            rel="noreferrer"
                            className="text-xs font-semibold text-[#D7FF3F] hover:underline"
                          >
                            Mở video
                          </a>
                        </div>
                      </div>
                    ))}
                  </div>
                </div>
              )}

              {/* Content Pillars */}
              <div className="mt-6">
                <h3 className="mb-3 text-sm font-semibold uppercase tracking-wider text-[#F4F7FB]/70">
                  Các chủ đề kênh thường đăng
                </h3>
                <div className="grid gap-3 sm:grid-cols-3">
                  {report.dna.pillars.map((p, idx) => (
                    <div key={idx} className="rounded-xl border border-[#1266C5]/30 bg-[#071A3A] p-4">
                      <div className="flex items-center justify-between">
                        <span className="font-semibold text-[#F4F7FB]">{p.label}</span>
                        <span className="text-sm font-bold text-[#D7FF3F]">{p.share_pct}%</span>
                      </div>
                      <div className="mt-2 h-1.5 w-full overflow-hidden rounded-full bg-[#10233F]">
                        <div className="h-full bg-[#1266C5]" style={{ width: `${Math.min(100, p.share_pct)}%` }} />
                      </div>
                    </div>
                  ))}
                </div>
              </div>
            </section>

            {/* 1.5 Real Reference Videos */}
            <section className="rounded-2xl border border-[#1266C5]/40 bg-[#10233F] p-6">
              <div className="mb-4">
                <h2 className="text-xl font-bold text-[#F4F7FB]">Video tham khảo thực tế</h2>
                <p className="text-xs text-[#F4F7FB]/70">
                  {report.reference_discovery_note || 'Tìm tự động từ các kênh công khai cùng ngách (loại trừ kênh của bạn).'}
                </p>
              </div>
              {(!report.reference_videos || report.reference_videos.length === 0) ? (
                <p className="text-sm text-[#F4F7FB]/75">
                  Chưa tìm được video tham khảo đủ tin cậy.
                </p>
              ) : (
                <div className="space-y-4">
                  {report.reference_videos.map((rv, idx) => (
                    <div
                      key={rv.external_video_id}
                      className="rounded-xl border border-[#1266C5]/30 bg-[#071A3A] p-4"
                    >
                      <div className="flex flex-col justify-between gap-3 sm:flex-row sm:items-start">
                        <div className="flex items-start gap-3">
                          {rv.thumbnail_url ? (
                            <img
                              src={rv.thumbnail_url}
                              alt={rv.caption || rv.external_video_id}
                              className="h-20 w-16 shrink-0 rounded-lg bg-[#10233F] object-cover"
                            />
                          ) : (
                            <div className="flex h-20 w-16 shrink-0 items-center justify-center rounded-lg bg-[#10233F] text-xs font-bold text-[#D7FF3F]">
                              #{idx + 1}
                            </div>
                          )}
                          <div className="min-w-0">
                            <div className="flex flex-wrap items-center gap-2">
                              <span className="font-semibold text-[#F4F7FB]">@{rv.channel_username}</span>
                              <span
                                className={`rounded-full px-2.5 py-0.5 text-[11px] font-medium ${
                                  rv.reference_group === 'off_topic_craft'
                                    ? 'bg-amber-500/20 text-amber-300'
                                    : 'bg-[#1266C5]/30 text-[#D7FF3F]'
                                }`}
                              >
                                {rv.reference_group === 'off_topic_craft'
                                  ? 'Ngoài chủ đề · Chỉ học cách quay dựng'
                                  : `Cùng chủ đề · ${rv.data_label}`}
                              </span>
                            </div>
                            {rv.caption && (
                              <p className="mt-1 line-clamp-2 text-xs text-[#F4F7FB]/80">{rv.caption}</p>
                            )}
                            <div className="mt-1.5 flex flex-wrap gap-3 text-[11px] text-[#F4F7FB]/60">
                              {rv.published_at && (
                                <span>{new Date(rv.published_at).toLocaleDateString('vi-VN')}</span>
                              )}
                              {rv.views != null && <span>{rv.views.toLocaleString('vi-VN')} lượt xem</span>}
                              {rv.likes != null && <span>{rv.likes.toLocaleString('vi-VN')} thích</span>}
                            </div>
                          </div>
                        </div>
                        <a
                          href={rv.url}
                          target="_blank"
                          rel="noreferrer"
                          className="shrink-0 rounded-lg bg-[#D7FF3F] px-3 py-1.5 text-xs font-bold text-[#071A3A] transition hover:brightness-95"
                        >
                          Mở video gốc trên TikTok →
                        </a>
                      </div>

                      {(rv.why_selected || rv.what_to_learn || rv.how_to_adapt || rv.opening_and_shots) && (
                        <div className="mt-4 grid gap-3 border-t border-[#1266C5]/20 pt-3 text-xs sm:grid-cols-2">
                          {rv.why_selected && (
                            <div>
                              <p className="font-semibold text-[#D7FF3F]">VÌ SAO VIDEO NÀY ĐƯỢC CHỌN</p>
                              <p className="mt-1 text-[#F4F7FB]/85">{rv.why_selected}</p>
                            </div>
                          )}
                          {rv.what_to_learn && (
                            <div>
                              <p className="font-semibold text-[#D7FF3F]">ĐIỂM KÊNH NÊN HỌC</p>
                              <p className="mt-1 text-[#F4F7FB]/85">{rv.what_to_learn}</p>
                            </div>
                          )}
                          {rv.how_to_adapt && (
                            <div>
                              <p className="font-semibold text-[#D7FF3F]">CÁCH LÀM LẠI THEO PHONG CÁCH RIÊNG</p>
                              <p className="mt-1 text-[#F4F7FB]/85">{rv.how_to_adapt}</p>
                            </div>
                          )}
                          {rv.opening_and_shots && (
                            <div>
                              <p className="font-semibold text-[#D7FF3F]">KỊCH BẢN MỞ ĐẦU &amp; CẢNH QUAY</p>
                              <p className="mt-1 text-[#F4F7FB]/85">{rv.opening_and_shots}</p>
                            </div>
                          )}
                        </div>
                      )}
                    </div>
                  ))}
                </div>
              )}
            </section>

            {/* 2. Trend & Music Ranking */}
            <section className="rounded-2xl border border-[#1266C5]/40 bg-[#10233F] p-6">
              <div className="mb-4 flex flex-col justify-between gap-3 sm:flex-row sm:items-center">
                <div>
                  <h2 className="text-xl font-bold text-[#F4F7FB]">Bảng xếp hạng Trend &amp; Âm nhạc phù hợp</h2>
                  <p className="text-xs text-[#F4F7FB]/70">
                    Cập nhật từ dữ liệu gần nhất · Sắp xếp theo mức độ phù hợp với kênh
                  </p>
                </div>
                <div className="flex flex-wrap gap-2 text-xs">
                  {[
                    { key: 'all', label: 'Tất cả' },
                    { key: 'topic', label: 'Trend nội dung' },
                    { key: 'audio', label: 'Âm nhạc' },
                    { key: 'hashtag', label: 'Hashtag' },
                  ].map((tab) => (
                    <button
                      key={tab.key}
                      type="button"
                      onClick={() => setTrendFilter(tab.key as typeof trendFilter)}
                      className={`rounded-lg px-3 py-1.5 font-medium transition ${
                        trendFilter === tab.key
                          ? 'bg-[#D7FF3F] text-[#071A3A]'
                          : 'bg-[#071A3A] text-[#F4F7FB]/80 hover:bg-[#0B4F9C]'
                      }`}
                    >
                      {tab.label}
                    </button>
                  ))}
                </div>
              </div>

              {filteredTrends.length === 0 ? (
                <p className="rounded-xl bg-[#071A3A] p-4 text-sm text-[#F4F7FB]/70">
                  Chưa có dữ liệu trend phù hợp trong nhóm này.
                </p>
              ) : (
                <div className="space-y-4">
                  {filteredTrends.slice(0, 5).map((t, idx) => (
                    <div
                      key={t.trend_id}
                      className="rounded-xl border border-[#1266C5]/40 bg-[#071A3A] p-5"
                    >
                      <div className="flex flex-col justify-between gap-3 sm:flex-row sm:items-center">
                        <div className="flex items-center gap-3">
                          <span className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-[#0B4F9C] text-sm font-bold text-[#F4F7FB]">
                            #{idx + 1}
                          </span>
                          <h3 className="text-base font-bold text-[#F4F7FB]">
                            {t.short_title || t.trend_name}
                          </h3>
                        </div>
                        <div className="flex shrink-0 flex-wrap items-center gap-2 text-xs">
                          <span className="rounded-full bg-[#0B4F9C]/50 px-3 py-1 font-medium text-[#F4F7FB]">
                            {t.lifecycle_label || 'Đang theo dõi'}
                          </span>
                          <span
                            className={`rounded-full px-3 py-1 font-bold ${
                              t.fit_label === 'Rất phù hợp'
                                ? 'bg-[#D7FF3F] text-[#071A3A]'
                                : 'bg-[#1266C5]/40 text-[#F4F7FB]'
                            }`}
                          >
                            {t.fit_label || 'Có thể thử'}
                          </span>
                        </div>
                      </div>

                      <div className="mt-4 grid gap-3 text-sm text-[#F4F7FB]/85 sm:grid-cols-2">
                        <div>
                          <p className="text-xs font-semibold uppercase tracking-wider text-[#D7FF3F]">
                            Trend này là gì
                          </p>
                          <p className="mt-1">{t.what_it_is || 'Chưa đủ dữ liệu để gợi ý cách triển khai'}</p>
                        </div>
                        <div>
                          <p className="text-xs font-semibold uppercase tracking-wider text-[#D7FF3F]">
                            Vì sao hợp với kênh
                          </p>
                          <p className="mt-1">{t.why_it_fits || 'Chưa đủ dữ liệu để gợi ý cách triển khai'}</p>
                        </div>
                        <div>
                          <p className="text-xs font-semibold uppercase tracking-wider text-[#F4F7FB]/70">
                            Cách quay gợi ý
                          </p>
                          <p className="mt-1">{t.how_to_film || 'Chưa đủ dữ liệu để gợi ý cách triển khai'}</p>
                        </div>
                        <div>
                          <p className="text-xs font-semibold uppercase tracking-wider text-[#F4F7FB]/70">
                            Điểm nhấn
                          </p>
                          <p className="mt-1">{t.highlight_tip || 'Chưa đủ dữ liệu để gợi ý cách triển khai'}</p>
                        </div>
                      </div>

                      <div className="mt-3 rounded-lg bg-[#10233F] px-3 py-2 text-xs text-[#F4F7FB]/80">
                        <strong className="text-amber-300">Lưu ý:</strong>{' '}
                        {t.caution_note || 'Chưa đủ dữ liệu để gợi ý cách triển khai'}
                      </div>
                      {t.source_url && (
                        <div className="mt-3 flex justify-end">
                          <a
                            href={t.source_url}
                            target="_blank"
                            rel="noreferrer"
                            className="inline-flex items-center gap-1.5 rounded-lg bg-[#1266C5]/30 px-3 py-1.5 text-xs font-semibold text-[#D7FF3F] transition hover:bg-[#1266C5]/50"
                          >
                            Xem video gốc đang trend →
                          </a>
                        </div>
                      )}
                    </div>
                  ))}
                </div>
              )}

              {report.anti_trends.length > 0 && (
                <div className="mt-6 rounded-xl border border-rose-500/30 bg-rose-950/20 p-4">
                  <h3 className="text-sm font-bold text-rose-300">Trend nên tránh (dễ lệch tệp khán giả)</h3>
                  <ul className="mt-2 space-y-2 text-xs text-rose-200/90">
                    {report.anti_trends.slice(0, 3).map((a) => (
                      <li key={a.trend_id}>
                        <strong>{a.trend_name}:</strong> {a.anti_trend_reason}
                      </li>
                    ))}
                  </ul>
                </div>
              )}
            </section>

            {/* 3. Actionable Video Ideas */}
            <section className="rounded-2xl border border-[#1266C5]/40 bg-[#10233F] p-6">
              <h2 className="mb-4 text-xl font-bold text-[#F4F7FB]">Gợi ý video tiếp theo cho kênh</h2>
              {report.ideas.length === 0 ? (
                <p className="text-sm text-[#F4F7FB]/70">Chưa có gợi ý nào khả dụng cho kênh này.</p>
              ) : (
                <div className="grid gap-5 md:grid-cols-2">
                  {report.ideas.map((idea, idx) => (
                    <article
                      key={idx}
                      className={`flex flex-col justify-between rounded-2xl border p-5 ${
                        idx === 0
                          ? 'border-[#D7FF3F]/60 bg-[#071A3A]'
                          : 'border-[#1266C5]/30 bg-[#071A3A]'
                      }`}
                    >
                      <div>
                        <div className="flex items-start justify-between gap-2">
                          <h3 className="text-base font-bold text-[#F4F7FB]">{idea.title}</h3>
                          {idx === 0 && (
                            <span className="shrink-0 rounded-full bg-[#D7FF3F] px-2.5 py-0.5 text-[11px] font-bold text-[#071A3A]">
                              Nên quay nhất
                            </span>
                          )}
                        </div>

                        <p className="mt-3 rounded-lg bg-[#10233F] p-3 text-sm text-[#F4F7FB]/90">
                          <strong className="text-[#D7FF3F]">Mở đầu 3s:</strong> {idea.hook_3s}
                        </p>

                        <ol className="mt-3 list-decimal space-y-1.5 pl-5 text-sm text-[#F4F7FB]/80">
                          {idea.outline.map((step, i) => (
                            <li key={i}>{step}</li>
                          ))}
                        </ol>

                        <div className="mt-4 flex flex-wrap gap-2 text-xs">
                          {idea.audio_id && (
                            <span className="rounded-lg bg-[#0B4F9C]/40 px-2.5 py-1 text-[#F4F7FB]">
                              Nhạc: {idea.audio_id}
                            </span>
                          )}
                          <span className="rounded-lg bg-[#10233F] px-2.5 py-1 text-[#F4F7FB]/80">
                            Độ khó: {DIFFICULTY_VI[idea.production_difficulty] || idea.production_difficulty}
                          </span>
                        </div>
                      </div>

                      <div className="mt-4 border-t border-[#1266C5]/20 pt-3">
                        <p className="text-xs font-semibold text-[#D7FF3F]">
                          {idea.growth_estimate_label || 'Chưa đủ dữ liệu để ước tính'}
                        </p>
                      </div>
                    </article>
                  ))}
                </div>
              )}

              {report.growth_disclaimer && (
                <p className="mt-4 text-xs text-[#F4F7FB]/60">{report.growth_disclaimer}</p>
              )}
            </section>

            {/* 4. Collapsed Technical Details */}
            <details className="rounded-2xl border border-[#1266C5]/30 bg-[#10233F] p-5 text-xs text-[#F4F7FB]/70">
              <summary className="cursor-pointer font-semibold text-[#F4F7FB]">
                Xem chi tiết phân tích (dành cho người dùng nâng cao)
              </summary>
              <div className="mt-3 space-y-1">
                <p>Job ID: {report.job_id}</p>
                <p>Nguồn dữ liệu: {report.data_source}</p>
                <p>Độ tin cậy DNA (hệ số): {report.dna.confidence}</p>
                {report.ideation_meta && <p>Ideation: {JSON.stringify(report.ideation_meta)}</p>}
              </div>
            </details>
          </>
        )}
      </main>
    </div>
  );
}
