import React, { useState, useEffect } from 'react';
import { SummaryItem, DocumentCoverage, KnowledgeBaseStatus } from '../types';
import { MarkdownRenderer } from './MarkdownRenderer';
import { Copy, Check, Download, RefreshCw, AlertCircle, ChevronDown, Sparkles } from 'lucide-react';

interface SummaryViewerProps {
  summaries: SummaryItem[];
  coverage?: DocumentCoverage | null;
  kbStatus?: KnowledgeBaseStatus | null;
  onRetryKB?: () => void;
  selectedModel: string;
  isLoading: boolean;
  error?: string | null;
  onGenerateNewTypes: (types: string[], forceRegenerate?: boolean) => void;
  activeFileName?: string;
  isDark?: boolean;
}

interface MCQQuestion {
  questionNumber: string;
  questionText: string;
  options: { key: string; text: string }[];
  correctAnswer: string;
  explanation: string;
}

const PRIMARY_FORMATS = [
  { id: 'short', label: 'Short' },
  { id: 'medium', label: 'Medium' },
  { id: 'detailed', label: 'Detailed' },
  { id: 'bullet', label: 'Bullets' },
  { id: 'takeaways', label: 'Takeaways' },
  { id: 'mcq', label: 'Quiz' },
];

const MORE_FORMATS = [
  { id: 'glossary', label: 'Glossary' },
  { id: 'extracted_details', label: 'Extracted Details' },
  { id: 'action_items', label: 'Action Items' },
  { id: 'faq', label: 'Generated FAQ' },
  { id: 'timeline', label: 'Timeline & Chapters' },
  { id: 'structured_json', label: 'Structured JSON' },
];

const ALL_FORMATS = [...PRIMARY_FORMATS, ...MORE_FORMATS];

function parseMCQ(content: string): MCQQuestion[] {
  const questions: MCQQuestion[] = [];
  const lines = content.split('\n').map((l) => l.trim()).filter(Boolean);
  let current: MCQQuestion | null = null;

  for (const line of lines) {
    const qMatch =
      line.match(/^\*\*Q(\d+)\.\s*(.*?)\*\*/i) ||
      line.match(/^Q(\d+)\.\s*(.*)/i) ||
      line.match(/^\*\*Q(\d+):\s*(.*?)\*\*/i);

    if (qMatch) {
      if (current) questions.push(current);
      current = {
        questionNumber: qMatch[1],
        questionText: qMatch[2].replace(/\*\*/g, ''),
        options: [],
        correctAnswer: '',
        explanation: '',
      };
      continue;
    }

    const optMatch = line.match(/^([A-D])\)\s*(.*)/i) || line.match(/^-\s*([A-D])\)\s*(.*)/i);
    if (optMatch && current) {
      let text = optMatch[2];
      if (text.includes('[CORRECT]')) {
        current.correctAnswer = optMatch[1].toUpperCase();
        text = text.replace('[CORRECT]', '').trim();
      }
      current.options.push({ key: optMatch[1].toUpperCase(), text });
      continue;
    }

    const ansMatch = line.match(/^\*\*Answer:\*\*\s*([A-D])\s*[—-]?\s*(.*)/i);
    if (ansMatch && current) {
      current.correctAnswer = ansMatch[1].toUpperCase();
      current.explanation = ansMatch[2] || '';
    }
  }

  if (current) questions.push(current);
  return questions;
}

export const SummaryViewer: React.FC<SummaryViewerProps> = ({
  summaries,
  coverage,
  kbStatus,
  onRetryKB,
  selectedModel,
  isLoading,
  error,
  onGenerateNewTypes,
  activeFileName,
  isDark = false,
}) => {
  const [activeTabId, setActiveTabId] = useState<string>('medium');
  const [isMoreOpen, setIsMoreOpen] = useState(false);
  const [copied, setCopied] = useState(false);
  const [quizState, setQuizState] = useState<Record<number, { selected: string | null; revealed: boolean }>>({});

  const activeFormat = ALL_FORMATS.find((f) => f.id === activeTabId) || ALL_FORMATS[0];
  const activeSummary = summaries.find((s) => s.summary_type === activeTabId) || null;

  useEffect(() => {
    setQuizState({});
  }, [activeSummary?.content]);

  const handleSelectTab = (id: string) => {
    setActiveTabId(id);
    setIsMoreOpen(false);
  };

  const handleCopy = async () => {
    if (!activeSummary?.content) return;
    try {
      await navigator.clipboard.writeText(activeSummary.content);
      setCopied(true);
      setTimeout(() => setCopied(false), 1800);
    } catch {
      // ignore clipboard errors
    }
  };

  const handleDownload = () => {
    if (!activeSummary?.content) return;
    const baseName = (activeFileName || 'summary').replace(/\.[^/.]+$/, '');
    const ext = activeTabId === 'structured_json' ? 'json' : 'md';
    const blob = new Blob([activeSummary.content], { type: 'text/plain;charset=utf-8' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `${baseName}-${activeTabId}.${ext}`;
    a.click();
    URL.revokeObjectURL(url);
  };

  const cardBg = isDark ? '#111827' : '#FFFFFF';
  const borderColor = isDark ? '#1F2937' : '#E2E8F0';
  const textPrimary = isDark ? '#F8FAFC' : '#0F172A';
  const textMuted = isDark ? '#94A3B8' : '#64748B';
  const subtleBg = isDark ? '#1E293B' : '#F8FAFC';
  const accent = '#4F46E5';

  const renderSkeleton = () => (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '16px', padding: '8px 0' }}>
      <style>{`@keyframes smPulse { 0%, 100% { opacity: 0.45; } 50% { opacity: 0.9; } }`}</style>
      {[85, 60, 95, 78, 90, 45].map((w, i) => (
        <div
          key={i}
          style={{
            height: i === 0 ? '24px' : '14px',
            width: `${w}%`,
            borderRadius: '6px',
            background: isDark ? '#1E293B' : '#E2E8F0',
            animation: 'smPulse 1.4s ease-in-out infinite',
          }}
        />
      ))}
      <div
        style={{
          height: '120px',
          width: '100%',
          borderRadius: '10px',
          background: isDark ? '#1E293B' : '#F1F5F9',
          marginTop: '8px',
          animation: 'smPulse 1.4s ease-in-out infinite',
        }}
      />
    </div>
  );

  const renderQuiz = (content: string) => {
    const questions = parseMCQ(content);
    if (questions.length === 0) {
      return <MarkdownRenderer content={content} isDark={isDark} />;
    }

    return (
      <div style={{ display: 'flex', flexDirection: 'column', gap: '18px' }}>
        {questions.map((q, idx) => {
          const state = quizState[idx] || { selected: null, revealed: false };
          return (
            <div
              key={idx}
              style={{
                border: `1px solid ${borderColor}`,
                borderRadius: '10px',
                padding: '18px',
                background: subtleBg,
              }}
            >
              <div style={{ fontWeight: 600, color: textPrimary, marginBottom: '12px', fontSize: '15px' }}>
                Q{q.questionNumber}. {q.questionText}
              </div>
              <div style={{ display: 'flex', flexDirection: 'column', gap: '8px' }}>
                {q.options.map((opt) => {
                  const isSelected = state.selected === opt.key;
                  const isCorrect = state.revealed && opt.key === q.correctAnswer;
                  const isWrong = state.revealed && isSelected && opt.key !== q.correctAnswer;
                  return (
                    <button
                      key={opt.key}
                      type="button"
                      onClick={() => setQuizState((prev) => ({ ...prev, [idx]: { selected: opt.key, revealed: true } }))}
                      style={{
                        textAlign: 'left',
                        padding: '10px 14px',
                        borderRadius: '8px',
                        border: `1px solid ${
                          isCorrect ? '#10B981' : isWrong ? '#EF4444' : isSelected ? accent : borderColor
                        }`,
                        background: isCorrect
                          ? isDark ? 'rgba(16, 185, 129, 0.15)' : '#ECFDF5'
                          : isWrong
                            ? isDark ? 'rgba(239, 68, 68, 0.15)' : '#FEF2F2'
                            : cardBg,
                        color: textPrimary,
                        cursor: 'pointer',
                        fontSize: '14px',
                        fontFamily: "'Inter', sans-serif",
                      }}
                    >
                      <strong style={{ marginRight: '8px' }}>{opt.key})</strong>
                      {opt.text}
                    </button>
                  );
                })}
              </div>
              {state.revealed && q.explanation && (
                <div style={{ marginTop: '10px', fontSize: '13px', color: textMuted }}>
                  <strong style={{ color: '#10B981' }}>Answer {q.correctAnswer}:</strong> {q.explanation}
                </div>
              )}
            </div>
          );
        })}
      </div>
    );
  };

  const isMoreActive = MORE_FORMATS.some((f) => f.id === activeTabId);

  return (
    <div
      style={{
        background: cardBg,
        border: `1px solid ${borderColor}`,
        borderRadius: '14px',
        boxShadow: isDark ? 'none' : '0 1px 3px rgba(15, 23, 42, 0.06)',
        display: 'flex',
        flexDirection: 'column',
        fontFamily: "'Inter', sans-serif",
        minHeight: '520px',
      }}
    >
      {/* Top Format Tabs + Action Buttons */}
      <div
        style={{
          padding: '14px 20px',
          borderBottom: `1px solid ${borderColor}`,
          display: 'flex',
          flexWrap: 'wrap',
          alignItems: 'center',
          justifyContent: 'space-between',
          gap: '12px',
        }}
      >
        <div style={{ display: 'flex', flexWrap: 'wrap', alignItems: 'center', gap: '6px' }}>
          {PRIMARY_FORMATS.map((fmt) => {
            const active = activeTabId === fmt.id;
            return (
              <button
                key={fmt.id}
                type="button"
                onClick={() => handleSelectTab(fmt.id)}
                style={{
                  padding: '7px 13px',
                  borderRadius: '8px',
                  border: `1px solid ${active ? accent : 'transparent'}`,
                  background: active ? accent : subtleBg,
                  color: active ? '#FFFFFF' : textMuted,
                  fontWeight: active ? 600 : 500,
                  fontSize: '13px',
                  cursor: 'pointer',
                  transition: 'all 0.15s ease',
                }}
              >
                {fmt.label}
              </button>
            );
          })}

          <div style={{ position: 'relative' }}>
            <button
              type="button"
              onClick={() => setIsMoreOpen(!isMoreOpen)}
              style={{
                padding: '7px 12px',
                borderRadius: '8px',
                border: `1px solid ${isMoreActive ? accent : borderColor}`,
                background: isMoreActive ? accent : cardBg,
                color: isMoreActive ? '#FFFFFF' : textMuted,
                fontWeight: 500,
                fontSize: '13px',
                cursor: 'pointer',
                display: 'flex',
                alignItems: 'center',
                gap: '4px',
              }}
            >
              {isMoreActive ? activeFormat.label : 'More'}
              <ChevronDown size={14} />
            </button>

            {isMoreOpen && (
              <div
                style={{
                  position: 'absolute',
                  top: '115%',
                  left: 0,
                  background: cardBg,
                  border: `1px solid ${borderColor}`,
                  borderRadius: '10px',
                  boxShadow: '0 10px 25px rgba(0, 0, 0, 0.15)',
                  padding: '6px',
                  minWidth: '190px',
                  zIndex: 50,
                }}
              >
                {MORE_FORMATS.map((fmt) => (
                  <button
                    key={fmt.id}
                    type="button"
                    onClick={() => handleSelectTab(fmt.id)}
                    style={{
                      width: '100%',
                      textAlign: 'left',
                      padding: '8px 12px',
                      borderRadius: '6px',
                      border: 'none',
                      background: activeTabId === fmt.id ? (isDark ? '#1E293B' : '#EEF2FF') : 'transparent',
                      color: activeTabId === fmt.id ? accent : textPrimary,
                      fontWeight: activeTabId === fmt.id ? 600 : 400,
                      fontSize: '13px',
                      cursor: 'pointer',
                    }}
                  >
                    {fmt.label}
                  </button>
                ))}
              </div>
            )}
          </div>
        </div>

        {/* Action Toolbar: Copy, Download, Regenerate */}
        <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
          <button
            type="button"
            onClick={handleCopy}
            disabled={!activeSummary}
            title="Copy summary"
            style={{
              display: 'flex',
              alignItems: 'center',
              gap: '6px',
              padding: '7px 12px',
              borderRadius: '8px',
              border: `1px solid ${borderColor}`,
              background: cardBg,
              color: textPrimary,
              fontSize: '13px',
              fontWeight: 500,
              cursor: activeSummary ? 'pointer' : 'not-allowed',
              opacity: activeSummary ? 1 : 0.5,
            }}
          >
            {copied ? <Check size={14} color="#10B981" /> : <Copy size={14} />}
            <span>{copied ? 'Copied' : 'Copy'}</span>
          </button>

          <button
            type="button"
            onClick={handleDownload}
            disabled={!activeSummary}
            title="Download Markdown"
            style={{
              display: 'flex',
              alignItems: 'center',
              gap: '6px',
              padding: '7px 12px',
              borderRadius: '8px',
              border: `1px solid ${borderColor}`,
              background: cardBg,
              color: textPrimary,
              fontSize: '13px',
              fontWeight: 500,
              cursor: activeSummary ? 'pointer' : 'not-allowed',
              opacity: activeSummary ? 1 : 0.5,
            }}
          >
            <Download size={14} />
            <span>Download</span>
          </button>

          <button
            type="button"
            onClick={() => onGenerateNewTypes([activeTabId], Boolean(activeSummary))}
            disabled={!activeFileName || isLoading}
            title={activeSummary ? 'Regenerate this summary with AI' : 'Generate this summary'}
            style={{
              display: 'flex',
              alignItems: 'center',
              gap: '6px',
              padding: '7px 13px',
              borderRadius: '8px',
              border: 'none',
              background: accent,
              color: '#FFFFFF',
              fontSize: '13px',
              fontWeight: 600,
              cursor: activeFileName && !isLoading ? 'pointer' : 'not-allowed',
              opacity: activeFileName && !isLoading ? 1 : 0.6,
            }}
          >
            <RefreshCw size={14} />
            <span>{activeSummary ? 'Regenerate' : 'Generate'}</span>
          </button>
        </div>
      </div>

      {/* Subheader: Active File, Coverage & Model */}
      <div
        style={{
          padding: '10px 24px',
          background: subtleBg,
          borderBottom: `1px solid ${borderColor}`,
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'space-between',
          flexWrap: 'wrap',
          gap: '8px',
          fontSize: '12.5px',
          color: textMuted,
        }}
      >
        <span>
          <strong style={{ color: textPrimary }}>{activeFormat.label}</strong>
          {activeFileName ? ` · ${activeFileName}` : ' · No document selected'}
        </span>
        <div style={{ display: 'flex', alignItems: 'center', gap: '12px', flexWrap: 'wrap' }}>
          {coverage && (
            <span
              style={{
                padding: '2px 9px',
                borderRadius: '999px',
                fontSize: '11.5px',
                fontWeight: 500,
                background:
                  coverage.remaining_words > 0 || coverage.remaining_pages > 0
                    ? isDark ? 'rgba(245, 158, 11, 0.18)' : '#FEF3C7'
                    : isDark ? 'rgba(16, 185, 129, 0.18)' : '#ECFDF5',
                color:
                  coverage.remaining_words > 0 || coverage.remaining_pages > 0
                    ? isDark ? '#FCD34D' : '#92400E'
                    : isDark ? '#6EE7B7' : '#065F46',
              }}
            >
              {coverage.remaining_words > 0 || coverage.remaining_pages > 0
                ? `${coverage.summarized_pages}/${coverage.total_pages} pages (${coverage.summarized_words.toLocaleString()} words) · ${coverage.remaining_pages} pages / ${coverage.remaining_words.toLocaleString()} words left`
                : `100% covered · ${coverage.total_pages} pages · ${coverage.total_words.toLocaleString()} words · 0 left`}
            </span>
          )}
          <span>Model: {coverage?.model_used || selectedModel}</span>
        </div>
      </div>

      {/* Main Reading Area */}
      <div style={{ padding: '24px 28px', flex: 1, overflowY: 'auto' }}>
        {kbStatus && (kbStatus.status === 'queued' || kbStatus.status === 'pending' || kbStatus.status === 'processing') && (
          <div
            style={{
              padding: '14px 16px',
              borderRadius: '10px',
              background: isDark ? 'rgba(79, 70, 229, 0.16)' : '#EEF2FF',
              border: `1px solid ${isDark ? 'rgba(99, 102, 241, 0.35)' : '#C7D2FE'}`,
              color: isDark ? '#C7D2FE' : '#312E81',
              fontSize: '13.5px',
              marginBottom: '18px',
            }}
          >
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '8px', fontWeight: 600 }}>
              <span>
                {kbStatus.status === 'queued'
                  ? 'Queued for processing...'
                  : kbStatus.total_pages > 0
                    ? `Processing page ${kbStatus.pages_processed} of ${kbStatus.total_pages}`
                    : 'Extracting document pages...'}
              </span>
              <span style={{ fontSize: '12px' }}>
                Batch {kbStatus.last_completed_batch}/{kbStatus.total_batches || '?'}
              </span>
            </div>
            <div style={{ width: '100%', height: '6px', borderRadius: '999px', background: isDark ? '#1E293B' : '#E0E7FF', overflow: 'hidden' }}>
              <div
                style={{
                  width: `${kbStatus.total_pages ? Math.round((kbStatus.pages_processed / kbStatus.total_pages) * 100) : 10}%`,
                  height: '100%',
                  background: accent,
                  transition: 'width 0.3s ease',
                }}
              />
            </div>
          </div>
        )}

        {kbStatus && kbStatus.status === 'failed' && (
          <div
            style={{
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'space-between',
              gap: '12px',
              padding: '12px 16px',
              borderRadius: '10px',
              background: isDark ? 'rgba(245, 158, 11, 0.14)' : '#FFFBEB',
              border: `1px solid ${isDark ? 'rgba(245, 158, 11, 0.35)' : '#FDE68A'}`,
              color: isDark ? '#FCD34D' : '#92400E',
              fontSize: '13px',
              marginBottom: '18px',
            }}
          >
            <span>
              Processing failed at page {kbStatus.pages_processed} of {kbStatus.total_pages || '?'} ({kbStatus.error_message || 'error'}).
            </span>
            {onRetryKB && (
              <button
                type="button"
                onClick={onRetryKB}
                style={{
                  padding: '6px 12px',
                  borderRadius: '6px',
                  border: 'none',
                  background: '#D97706',
                  color: '#FFFFFF',
                  fontSize: '12px',
                  fontWeight: 600,
                  cursor: 'pointer',
                  flexShrink: 0,
                }}
              >
                Retry
              </button>
            )}
          </div>
        )}

        {error && (
          <div
            style={{
              display: 'flex',
              alignItems: 'flex-start',
              justifyContent: 'space-between',
              gap: '12px',
              padding: '14px 16px',
              borderRadius: '10px',
              background: isDark ? 'rgba(239, 68, 68, 0.14)' : '#FEF2F2',
              border: `1px solid ${isDark ? 'rgba(239, 68, 68, 0.4)' : '#FECACA'}`,
              color: isDark ? '#FCA5A5' : '#991B1B',
              fontSize: '13.5px',
              marginBottom: '18px',
            }}
          >
            <div style={{ display: 'flex', alignItems: 'flex-start', gap: '10px' }}>
              <AlertCircle size={18} style={{ flexShrink: 0, marginTop: '2px' }} />
              <div>
                <div style={{ fontWeight: 600, marginBottom: '2px' }}>Summary generation failed</div>
                <div>{error}</div>
              </div>
            </div>
            {activeFileName && (
              <button
                type="button"
                onClick={() => onGenerateNewTypes([activeTabId])}
                style={{
                  padding: '6px 12px',
                  borderRadius: '6px',
                  border: 'none',
                  background: '#DC2626',
                  color: '#FFFFFF',
                  fontSize: '12.5px',
                  fontWeight: 600,
                  cursor: 'pointer',
                  flexShrink: 0,
                }}
              >
                Retry
              </button>
            )}
          </div>
        )}

        {isLoading ? (
          renderSkeleton()
        ) : activeSummary ? (
          activeTabId === 'mcq' ? (
            renderQuiz(activeSummary.content)
          ) : (
            <MarkdownRenderer content={activeSummary.content} isDark={isDark} />
          )
        ) : (
          <div
            style={{
              textAlign: 'center',
              padding: '64px 20px',
              color: textMuted,
              display: 'flex',
              flexDirection: 'column',
              alignItems: 'center',
              gap: '12px',
            }}
          >
            <Sparkles size={32} color={accent} />
            <div style={{ fontSize: '16px', fontWeight: 600, color: textPrimary }}>
              {activeFileName ? `Generate ${activeFormat.label}` : 'Select or upload a document'}
            </div>
            <p style={{ maxWidth: '420px', margin: 0, fontSize: '13.5px', lineHeight: 1.6 }}>
              {activeFileName
                ? 'Click the button below to synthesize this format using the full document.'
                : 'Upload a PDF, image, audio file, or URL from the left sidebar to begin.'}
            </p>
            {activeFileName && (
              <button
                type="button"
                onClick={() => onGenerateNewTypes([activeTabId])}
                style={{
                  marginTop: '6px',
                  padding: '9px 18px',
                  borderRadius: '8px',
                  border: 'none',
                  background: accent,
                  color: '#FFFFFF',
                  fontWeight: 600,
                  fontSize: '13.5px',
                  cursor: 'pointer',
                }}
              >
                Generate {activeFormat.label}
              </button>
            )}
          </div>
        )}
      </div>
    </div>
  );
};
