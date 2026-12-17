import React, { useState } from 'react';
import { ChatMessage, FileItem } from '../types';
import { MarkdownRenderer } from './MarkdownRenderer';
import { Send, Sparkles, X, BookOpen } from 'lucide-react';

interface ChatInterfaceProps {
  messages: ChatMessage[];
  onSendMessage: (text: string, useFullContext: boolean, useFileContext: boolean) => void;
  selectedModel: string;
  selectedFile: FileItem | null;
  isDark?: boolean;
  isLoading?: boolean;
  onClosePanel?: () => void;
}

const SUGGESTED_QUESTIONS = [
  'What are the main subjects, codes, and credits?',
  'Summarize the key takeaways and conclusions.',
  'What labs, books, or marking scheme are listed?',
];

export const ChatInterface: React.FC<ChatInterfaceProps> = ({
  messages,
  onSendMessage,
  selectedModel,
  selectedFile,
  isDark = false,
  isLoading = false,
  onClosePanel,
}) => {
  const [inputText, setInputText] = useState('');
  const [useAttachedFile, setUseAttachedFile] = useState(true);
  const [isFullContext, setIsFullContext] = useState(false);

  const cardBg = isDark ? '#111827' : '#FFFFFF';
  const subtleBg = isDark ? '#1E293B' : '#EDF2F7';
  const borderColor = isDark ? '#1F2937' : '#D8DEE9';
  const textPrimary = isDark ? '#F8FAFC' : '#111827';
  const textMuted = isDark ? '#94A3B8' : '#6B7280';
  const accent = '#146EF5';

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    if (!inputText.trim() || isLoading) return;
    onSendMessage(inputText.trim(), isFullContext, useAttachedFile);
    setInputText('');
  };

  return (
    <div
      style={{
        display: 'flex',
        flexDirection: 'column',
        height: '100%',
        background: cardBg,
        border: `1px solid ${borderColor}`,
        borderRadius: '14px',
        fontFamily: "'Inter', sans-serif",
        overflow: 'hidden',
      }}
    >
      {/* Panel Header */}
      <div
        style={{
          padding: '14px 16px',
          borderBottom: `1px solid ${borderColor}`,
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'space-between',
          gap: '8px',
        }}
      >
        <div>
          <div style={{ fontWeight: 600, fontSize: '14px', color: textPrimary, display: 'flex', alignItems: 'center', gap: '6px' }}>
            <Sparkles size={15} color={accent} />
            <span>Ask AI</span>
          </div>
          <div style={{ fontSize: '11.5px', color: textMuted, marginTop: '2px' }}>
            {selectedModel} · {selectedFile ? selectedFile.filename : 'General mode'}
          </div>
        </div>
        {onClosePanel && (
          <button
            type="button"
            onClick={onClosePanel}
            title="Collapse chat panel"
            style={{
              background: subtleBg,
              border: `1px solid ${borderColor}`,
              borderRadius: '6px',
              padding: '4px',
              color: textMuted,
              cursor: 'pointer',
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'center',
            }}
          >
            <X size={15} />
          </button>
        )}
      </div>

      {/* Context Toggles */}
      <div
        style={{
          padding: '8px 14px',
          background: subtleBg,
          borderBottom: `1px solid ${borderColor}`,
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'space-between',
          fontSize: '12px',
          color: textMuted,
          gap: '8px',
        }}
      >
        <label style={{ display: 'flex', alignItems: 'center', gap: '6px', cursor: 'pointer' }}>
          <input
            type="checkbox"
            checked={useAttachedFile}
            onChange={(e) => setUseAttachedFile(e.target.checked)}
            style={{ accentColor: accent }}
          />
          <span>Use active doc</span>
        </label>
        {useAttachedFile && (
          <label style={{ display: 'flex', alignItems: 'center', gap: '6px', cursor: 'pointer' }}>
            <input
              type="checkbox"
              checked={isFullContext}
              onChange={(e) => setIsFullContext(e.target.checked)}
              style={{ accentColor: accent }}
            />
            <span>Full context</span>
          </label>
        )}
      </div>

      {/* Messages Area */}
      <div
        style={{
          flex: 1,
          overflowY: 'auto',
          padding: '16px',
          display: 'flex',
          flexDirection: 'column',
          gap: '12px',
        }}
      >
        {messages.length === 0 ? (
          <div style={{ display: 'flex', flexDirection: 'column', gap: '10px', marginTop: '8px' }}>
            <div style={{ fontSize: '12.5px', color: textMuted, lineHeight: 1.5 }}>
              Ask any question about your uploaded document. Answers include source citations.
            </div>
            <div style={{ display: 'flex', flexDirection: 'column', gap: '6px' }}>
              {SUGGESTED_QUESTIONS.map((q, i) => (
                <button
                  key={i}
                  type="button"
                  onClick={() => onSendMessage(q, isFullContext, useAttachedFile)}
                  style={{
                    textAlign: 'left',
                    padding: '9px 12px',
                    borderRadius: '8px',
                    border: `1px solid ${borderColor}`,
                    background: subtleBg,
                    color: textPrimary,
                    fontSize: '12.5px',
                    cursor: 'pointer',
                    lineHeight: 1.4,
                  }}
                >
                  {q}
                </button>
              ))}
            </div>
          </div>
        ) : (
          messages.map((msg) => {
            const isUser = msg.sender === 'user';
            return (
              <div
                key={msg.id}
                style={{
                  alignSelf: isUser ? 'flex-end' : 'flex-start',
                  maxWidth: '92%',
                  padding: '10px 13px',
                  borderRadius: '10px',
                  background: isUser ? accent : subtleBg,
                  color: isUser ? '#FFFFFF' : textPrimary,
                  border: isUser ? 'none' : `1px solid ${borderColor}`,
                  fontSize: '13.5px',
                  lineHeight: 1.55,
                }}
              >
                {isUser ? (
                  <div>{msg.content}</div>
                ) : (
                  <>
                    <MarkdownRenderer content={msg.content} isDark={isDark} />
                    {msg.citations && msg.citations.length > 0 && (
                      <div style={{ display: 'flex', flexWrap: 'wrap', gap: '6px', marginTop: '8px' }}>
                        {msg.citations.map((c, cIdx) => (
                          <span
                            key={cIdx}
                            title={c.source_text}
                            style={{
                              display: 'inline-flex',
                              alignItems: 'center',
                              gap: '4px',
                              padding: '2px 8px',
                              borderRadius: '999px',
                              background: isDark ? 'rgba(20, 110, 245, 0.18)' : '#EAF2FF',
                              color: isDark ? '#93C5FD' : accent,
                              fontSize: '11px',
                              fontWeight: 500,
                            }}
                          >
                            <BookOpen size={11} />
                            Page {c.page_number || 1}
                          </span>
                        ))}
                      </div>
                    )}
                  </>
                )}
              </div>
            );
          })
        )}

        {isLoading && (
          <div
            style={{
              alignSelf: 'flex-start',
              padding: '10px 14px',
              borderRadius: '10px',
              background: subtleBg,
              border: `1px solid ${borderColor}`,
              color: textMuted,
              fontSize: '12.5px',
            }}
          >
            Thinking...
          </div>
        )}
      </div>

      {/* Input Form */}
      <form
        onSubmit={handleSubmit}
        style={{
          padding: '12px',
          borderTop: `1px solid ${borderColor}`,
          display: 'flex',
          gap: '8px',
          background: cardBg,
        }}
      >
        <input
          type="text"
          value={inputText}
          onChange={(e) => setInputText(e.target.value)}
          placeholder="Ask a question..."
          style={{
            flex: 1,
            padding: '9px 12px',
            borderRadius: '8px',
            border: `1px solid ${borderColor}`,
            background: subtleBg,
            color: textPrimary,
            fontSize: '13.5px',
            outline: 'none',
            fontFamily: "'Inter', sans-serif",
          }}
        />
        <button
          type="submit"
          disabled={!inputText.trim() || isLoading}
          style={{
            padding: '9px 13px',
            borderRadius: '8px',
            border: 'none',
            background: accent,
            color: '#FFFFFF',
            cursor: inputText.trim() && !isLoading ? 'pointer' : 'not-allowed',
            opacity: inputText.trim() && !isLoading ? 1 : 0.6,
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'center',
          }}
        >
          <Send size={15} />
        </button>
      </form>
    </div>
  );
};
