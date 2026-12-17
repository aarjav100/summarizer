import React, { useState, useEffect } from 'react';
import { Link } from 'react-router-dom';
import { FileItem, LLMModel, SummaryItem, ChatMessage, DocumentCoverage, KnowledgeBaseStatus } from '../types';
import { UserProfile } from './Header';
import { SummaryViewer } from './SummaryViewer';
import { ChatInterface } from './ChatInterface';
import {
  Upload,
  FileText,
  Sun,
  Moon,
  MessageSquare,
  PanelLeft,
  X,
  LogOut,
  LogIn,
  Cpu,
} from 'lucide-react';

interface WorkspacePageProps {
  currentUser: UserProfile | null;
  onOpenLogin: () => void;
  onLogout: () => void;
  models: LLMModel[];
  selectedModel: string;
  onSelectModel: (id: string) => void;
  files: FileItem[];
  selectedFile: FileItem | null;
  onSelectFile: (file: FileItem) => void;
  onOpenUpload: () => void;
  summaries: SummaryItem[];
  summaryCoverage?: DocumentCoverage | null;
  kbStatus?: KnowledgeBaseStatus | null;
  onRetryKB?: () => void;
  isLoadingSummary: boolean;
  summaryError: string | null;
  onGenerateNewTypes: (types: string[], forceRegenerate?: boolean) => void;
  chatMessages: ChatMessage[];
  isLoadingChat: boolean;
  onSendMessage: (text: string, useFullContext: boolean, useFileContext: boolean) => void;
  isDark?: boolean;
  onToggleTheme?: () => void;
}

export const WorkspacePage: React.FC<WorkspacePageProps> = ({
  currentUser,
  onOpenLogin,
  onLogout,
  models,
  selectedModel,
  onSelectModel,
  files,
  selectedFile,
  onSelectFile,
  onOpenUpload,
  summaries,
  summaryCoverage,
  kbStatus,
  onRetryKB,
  isLoadingSummary,
  summaryError,
  onGenerateNewTypes,
  chatMessages,
  isLoadingChat,
  onSendMessage,
  isDark: controlledIsDark,
  onToggleTheme,
}) => {
  const [localIsDark, setLocalIsDark] = useState<boolean>(() => localStorage.getItem('ws_theme') === 'dark');
  const isDark = controlledIsDark !== undefined ? controlledIsDark : localIsDark;
  const toggleTheme = onToggleTheme || (() => setLocalIsDark(!localIsDark));
  const [isChatOpen, setIsChatOpen] = useState<boolean>(() =>
    typeof window !== 'undefined' ? window.innerWidth >= 1024 : true
  );
  const [isMobileSidebarOpen, setIsMobileSidebarOpen] = useState(false);

  useEffect(() => {
    if (controlledIsDark === undefined) {
      localStorage.setItem('ws_theme', isDark ? 'dark' : 'light');
    }
  }, [isDark, controlledIsDark]);

  const pageBg = isDark ? '#0B1120' : '#F5F7FA';
  const cardBg = isDark ? '#111827' : '#FFFFFF';
  const subtleBg = isDark ? '#1E293B' : '#EDF2F7';
  const borderColor = isDark ? '#1F2937' : '#D8DEE9';
  const textPrimary = isDark ? '#F8FAFC' : '#111827';
  const textMuted = isDark ? '#94A3B8' : '#6B7280';
  const accent = '#146EF5';

  const renderSidebarContent = () => (
    <div style={{ display: 'flex', flexDirection: 'column', height: '100%', gap: '16px' }}>
      <button
        type="button"
        onClick={() => {
          onOpenUpload();
          setIsMobileSidebarOpen(false);
        }}
        style={{
          width: '100%',
          padding: '11px 14px',
          borderRadius: '10px',
          border: 'none',
          background: accent,
          color: '#FFFFFF',
          fontWeight: 600,
          fontSize: '13.5px',
          cursor: 'pointer',
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'center',
          gap: '8px',
        }}
      >
        <Upload size={16} />
        <span>Upload Document</span>
      </button>

      <div style={{ fontSize: '11px', fontWeight: 600, letterSpacing: '0.06em', textTransform: 'uppercase', color: textMuted }}>
        Documents ({files.length})
      </div>

      <div style={{ flex: 1, overflowY: 'auto', display: 'flex', flexDirection: 'column', gap: '6px' }}>
        {files.length === 0 ? (
          <div style={{ fontSize: '13px', color: textMuted, padding: '12px 4px' }}>
            No documents uploaded yet.
          </div>
        ) : (
          files.map((f) => {
            const active = selectedFile?.id === f.id;
            return (
              <button
                key={f.id}
                type="button"
                onClick={() => {
                  onSelectFile(f);
                  setIsMobileSidebarOpen(false);
                }}
                style={{
                  width: '100%',
                  textAlign: 'left',
                  padding: '10px 12px',
                  borderRadius: '10px',
                  border: `1px solid ${active ? accent : 'transparent'}`,
                  background: active ? (isDark ? 'rgba(20, 110, 245, 0.16)' : '#EAF2FF') : subtleBg,
                  color: active ? (isDark ? '#93C5FD' : accent) : textPrimary,
                  cursor: 'pointer',
                  display: 'flex',
                  alignItems: 'flex-start',
                  gap: '10px',
                }}
              >
                <FileText size={16} style={{ flexShrink: 0, marginTop: '2px' }} />
                <div style={{ minWidth: 0, flex: 1 }}>
                  <div
                    style={{
                      fontSize: '13px',
                      fontWeight: active ? 600 : 500,
                      whiteSpace: 'nowrap',
                      overflow: 'hidden',
                      textOverflow: 'ellipsis',
                    }}
                  >
                    {f.filename}
                  </div>
                  <div style={{ fontSize: '11px', color: textMuted, marginTop: '2px', textTransform: 'uppercase' }}>
                    {f.file_type}
                  </div>
                </div>
              </button>
            );
          })
        )}
      </div>
    </div>
  );

  return (
    <div
      style={{
        minHeight: '100vh',
        background: pageBg,
        color: textPrimary,
        fontFamily: "'Inter', sans-serif",
        display: 'flex',
        flexDirection: 'column',
      }}
    >
      <style>{`
        .ws-desktop-sidebar { display: none; }
        .ws-mobile-only { display: inline-flex; }
        .ws-chat-desktop { display: none; }
        @media (min-width: 1024px) {
          .ws-desktop-sidebar { display: flex; }
          .ws-mobile-only { display: none; }
          .ws-chat-desktop { display: block; }
        }
      `}</style>

      {/* Top Navigation Bar */}
      <header
        style={{
          background: cardBg,
          borderBottom: `1px solid ${borderColor}`,
          padding: '12px 20px',
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'space-between',
          gap: '12px',
          flexWrap: 'wrap',
          position: 'sticky',
          top: 0,
          zIndex: 40,
        }}
      >
        <div style={{ display: 'flex', alignItems: 'center', gap: '12px' }}>
          <button
            type="button"
            className="ws-mobile-only"
            onClick={() => setIsMobileSidebarOpen(true)}
            title="Open documents sidebar"
            style={{
              padding: '7px',
              borderRadius: '8px',
              border: `1px solid ${borderColor}`,
              background: subtleBg,
              color: textPrimary,
              cursor: 'pointer',
              alignItems: 'center',
              justifyContent: 'center',
            }}
          >
            <PanelLeft size={17} />
          </button>

          <Link
            to="/"
            style={{
              display: 'flex',
              alignItems: 'center',
              gap: '10px',
              textDecoration: 'none',
              color: textPrimary,
            }}
          >
            <img
              src="/logo.png"
              alt="SummaMind"
              style={{ width: '32px', height: '32px', borderRadius: '8px', objectFit: 'cover' }}
            />
            <span style={{ fontWeight: 700, fontSize: '16px', letterSpacing: '-0.01em' }}>
              SummaMind
            </span>
          </Link>
        </div>

        <div style={{ display: 'flex', alignItems: 'center', gap: '10px', flexWrap: 'wrap' }}>
          {/* Model Selector */}
          <div
            style={{
              display: 'flex',
              alignItems: 'center',
              gap: '6px',
              padding: '6px 10px',
              borderRadius: '8px',
              border: `1px solid ${borderColor}`,
              background: subtleBg,
            }}
          >
            <Cpu size={14} color={accent} />
            <select
              value={selectedModel}
              onChange={(e) => onSelectModel(e.target.value)}
              style={{
                background: 'transparent',
                border: 'none',
                color: textPrimary,
                fontSize: '13px',
                fontWeight: 500,
                outline: 'none',
                cursor: 'pointer',
                fontFamily: "'Inter', sans-serif",
              }}
            >
              {(models.length > 0
                ? models
                : [{ id: 'auto-router', name: 'Smart AI Router' }]
              ).map((m) => (
                <option key={m.id} value={m.id} style={{ background: cardBg, color: textPrimary }}>
                  {m.name}
                </option>
              ))}
            </select>
          </div>

          {/* Dark Mode Toggle */}
          <button
            type="button"
            onClick={toggleTheme}
            title={isDark ? 'Switch to light mode' : 'Switch to dark mode'}
            style={{
              padding: '7px 10px',
              borderRadius: '8px',
              border: `1px solid ${borderColor}`,
              background: subtleBg,
              color: textPrimary,
              cursor: 'pointer',
              display: 'flex',
              alignItems: 'center',
              gap: '6px',
              fontSize: '13px',
            }}
          >
            {isDark ? <Sun size={15} /> : <Moon size={15} />}
          </button>

          {/* Toggle Chat Panel */}
          <button
            type="button"
            onClick={() => setIsChatOpen(!isChatOpen)}
            style={{
              padding: '7px 12px',
              borderRadius: '8px',
              border: `1px solid ${isChatOpen ? accent : borderColor}`,
              background: isChatOpen ? (isDark ? 'rgba(20, 110, 245, 0.16)' : '#EAF2FF') : subtleBg,
              color: isChatOpen ? (isDark ? '#93C5FD' : accent) : textPrimary,
              fontWeight: 500,
              fontSize: '13px',
              cursor: 'pointer',
              display: 'flex',
              alignItems: 'center',
              gap: '6px',
            }}
          >
            <MessageSquare size={15} />
            <span>Chat</span>
          </button>

          {/* Auth Action */}
          {currentUser ? (
            <button
              type="button"
              onClick={onLogout}
              title={`Signed in as ${currentUser.name}`}
              style={{
                padding: '7px 12px',
                borderRadius: '8px',
                border: `1px solid ${borderColor}`,
                background: cardBg,
                color: textPrimary,
                fontSize: '13px',
                fontWeight: 500,
                cursor: 'pointer',
                display: 'flex',
                alignItems: 'center',
                gap: '6px',
              }}
            >
              <span>{currentUser.name}</span>
              <LogOut size={14} color={textMuted} />
            </button>
          ) : (
            <button
              type="button"
              onClick={onOpenLogin}
              style={{
                padding: '7px 12px',
                borderRadius: '8px',
                border: `1px solid ${borderColor}`,
                background: cardBg,
                color: textPrimary,
                fontSize: '13px',
                fontWeight: 500,
                cursor: 'pointer',
                display: 'flex',
                alignItems: 'center',
                gap: '6px',
              }}
            >
              <LogIn size={14} />
              <span>Log In</span>
            </button>
          )}
        </div>
      </header>

      {/* Main 3-Pane Workspace Body */}
      <div
        style={{
          flex: 1,
          display: 'flex',
          gap: '16px',
          padding: '16px 20px',
          maxWidth: '1600px',
          width: '100%',
          margin: '0 auto',
          boxSizing: 'border-box',
          alignItems: 'stretch',
        }}
      >
        {/* Left Sidebar (Desktop) */}
        <aside
          className="ws-desktop-sidebar"
          style={{
            width: '260px',
            flexShrink: 0,
            background: cardBg,
            border: `1px solid ${borderColor}`,
            borderRadius: '14px',
            padding: '16px',
            flexDirection: 'column',
            maxHeight: 'calc(100vh - 96px)',
            position: 'sticky',
            top: '76px',
          }}
        >
          {renderSidebarContent()}
        </aside>

        {/* Center Wide Reading Area */}
        <main style={{ flex: 1, minWidth: 0 }}>
          <SummaryViewer
            summaries={summaries}
            coverage={summaryCoverage}
            kbStatus={kbStatus}
            onRetryKB={onRetryKB}
            selectedModel={selectedModel}
            isLoading={isLoadingSummary}
            error={summaryError}
            onGenerateNewTypes={onGenerateNewTypes}
            activeFileName={selectedFile?.filename}
            isDark={isDark}
          />
        </main>

        {/* Collapsible Right Chat Panel (Desktop) */}
        {isChatOpen && (
          <aside
            className="ws-chat-desktop"
            style={{
              width: '340px',
              flexShrink: 0,
              height: 'calc(100vh - 96px)',
              position: 'sticky',
              top: '76px',
            }}
          >
            <ChatInterface
              messages={chatMessages}
              onSendMessage={onSendMessage}
              selectedModel={selectedModel}
              selectedFile={selectedFile}
              isDark={isDark}
              isLoading={isLoadingChat}
              onClosePanel={() => setIsChatOpen(false)}
            />
          </aside>
        )}
      </div>

      {/* Mobile Left Sidebar Drawer */}
      {isMobileSidebarOpen && (
        <div
          onClick={() => setIsMobileSidebarOpen(false)}
          style={{
            position: 'fixed',
            inset: 0,
            background: 'rgba(15, 23, 42, 0.5)',
            zIndex: 60,
            display: 'flex',
          }}
        >
          <div
            onClick={(e) => e.stopPropagation()}
            style={{
              width: '280px',
              maxWidth: '85vw',
              height: '100%',
              background: cardBg,
              padding: '16px',
              display: 'flex',
              flexDirection: 'column',
              gap: '12px',
            }}
          >
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
              <span style={{ fontWeight: 700, fontSize: '15px' }}>Documents</span>
              <button
                type="button"
                onClick={() => setIsMobileSidebarOpen(false)}
                style={{ background: 'none', border: 'none', color: textMuted, cursor: 'pointer' }}
              >
                <X size={18} />
              </button>
            </div>
            {renderSidebarContent()}
          </div>
        </div>
      )}

      {/* Mobile Chat Drawer */}
      {isChatOpen && (
        <div
          className="ws-mobile-only"
          style={{
            position: 'fixed',
            bottom: '16px',
            right: '16px',
            left: '16px',
            height: '65vh',
            zIndex: 55,
            boxShadow: '0 20px 50px rgba(0, 0, 0, 0.25)',
            borderRadius: '14px',
          }}
        >
          <div style={{ width: '100%', height: '100%' }}>
            <ChatInterface
              messages={chatMessages}
              onSendMessage={onSendMessage}
              selectedModel={selectedModel}
              selectedFile={selectedFile}
              isDark={isDark}
              isLoading={isLoadingChat}
              onClosePanel={() => setIsChatOpen(false)}
            />
          </div>
        </div>
      )}
    </div>
  );
};
