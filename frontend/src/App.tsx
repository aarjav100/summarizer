import React, { useState, useEffect } from 'react';
import { SEO } from './components/SEO';
import { BrowserRouter, Routes, Route, useNavigate, useLocation } from 'react-router-dom';
import { Header, UserProfile } from './components/Header';
import { UploadModal } from './components/UploadModal';
import { WorkspacePage } from './components/WorkspacePage';
import { LandingPage } from './components/LandingPage';
import { LoginModal } from './components/LoginModal';
import { AuthPage } from './components/AuthPage';
import { AboutPage } from './components/AboutPage';
import { ContactPage } from './components/ContactPage';
import { HelpCenterPage } from './components/HelpCenterPage';
import { PrivacyPolicyPage } from './components/PrivacyPolicyPage';
import { TermsPage } from './components/TermsPage';
import { CookiePolicyPage } from './components/CookiePolicyPage';
import { Footer } from './components/Footer';
import { LLMModel, Project, FileItem, SummaryItem, ChatMessage, DocumentCoverage, KnowledgeBaseStatus } from './types';

const getApiBaseUrl = () => {
  if (typeof window !== 'undefined' && (window.location.hostname === 'localhost' || window.location.hostname === '127.0.0.1')) {
    return 'http://localhost:8000';
  }
  return import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000';
};

const API_BASE_URL = getApiBaseUrl();

const AppContent: React.FC = () => {
  const navigate = useNavigate();
  const location = useLocation();
  const isWorkspaceRoute = location.pathname === '/workspace';
  const [models, setModels] = useState<LLMModel[]>([]);
  const [selectedModel, setSelectedModel] = useState<string>('auto-router');
  const [projects, setProjects] = useState<Project[]>([]);
  const [selectedProject, setSelectedProject] = useState<string>('proj-1');
  const [files, setFiles] = useState<FileItem[]>([]);
  const [selectedFile, setSelectedFile] = useState<FileItem | null>(null);
  
  const [summaries, setSummaries] = useState<SummaryItem[]>([]);
  const [summaryCoverage, setSummaryCoverage] = useState<DocumentCoverage | null>(null);
  const [kbStatus, setKbStatus] = useState<KnowledgeBaseStatus | null>(null);
  const [isLoadingSummary, setIsLoadingSummary] = useState(false);
  const [summaryError, setSummaryError] = useState<string | null>(null);
  const [isUploadOpen, setIsUploadOpen] = useState(false);
  const [chatMessages, setChatMessages] = useState<ChatMessage[]>([]);
  const [isLoadingChat, setIsLoadingChat] = useState(false);

  const [isDark, setIsDark] = useState<boolean>(() => localStorage.getItem('ws_theme') === 'dark');

  useEffect(() => {
    localStorage.setItem('ws_theme', isDark ? 'dark' : 'light');
    document.documentElement.setAttribute('data-theme', isDark ? 'dark' : 'light');
  }, [isDark]);

  // Authentication states (Name, Email, Password)
  const [isLoginOpen, setIsLoginOpen] = useState(false);
  const [currentUser, setCurrentUser] = useState<UserProfile | null>(() => {
    const saved = localStorage.getItem('custom_user');
    return saved ? JSON.parse(saved) : null;
  });

  const handleAuthSuccess = (userProfile: UserProfile, token?: string) => {
    setCurrentUser(userProfile);
    localStorage.setItem('custom_user', JSON.stringify(userProfile));
    if (token) {
      localStorage.setItem('auth_token', token);
    }
    fetchFilesFromAPI();
  };

  const getAuthHeaders = async (customHeaders: Record<string, string> = {}): Promise<Record<string, string>> => {
    const token = localStorage.getItem('auth_token');
    const authHeader = token ? `Bearer ${token}` : 'Bearer demo_user_token_9999';
    return {
      'Authorization': authHeader,
      ...customHeaders
    };
  };

  useEffect(() => {
    const params = new URLSearchParams(window.location.search);
    if (params.get('workspace') === 'true') {
      navigate('/workspace');
    }
  }, [navigate]);

  useEffect(() => {
    getAuthHeaders().then((headers) => {
      fetch(`${API_BASE_URL}/api/v1/models`, { headers })
        .then((res) => res.json())
        .then((data) => {
          if (Array.isArray(data)) setModels(data);
        })
        .catch(() => {
          setModels([
            { id: 'auto-router', name: 'Smart AI Router', provider: 'System Auto', description: 'Auto-detect best model', max_tokens: 1000000, input_cost_per_1k: 0.0, output_cost_per_1k: 0.0, supports_vision: true },
            { id: 'gpt-4.1', name: 'GPT-4.1 Turbo', provider: 'OpenAI', description: 'High precision structural extraction', max_tokens: 128000, input_cost_per_1k: 0.0025, output_cost_per_1k: 0.0075, supports_vision: true },
            { id: 'claude-sonnet-5', name: 'Claude Sonnet 5', provider: 'Anthropic Claude', description: 'Detailed synthesis', max_tokens: 200000, input_cost_per_1k: 0.003, output_cost_per_1k: 0.015, supports_vision: true },
            { id: 'gemini-2.5-pro', name: 'Gemini 2.5 Pro', provider: 'Google Gemini', description: 'Multimodal processing', max_tokens: 1000000, input_cost_per_1k: 0.00035, output_cost_per_1k: 0.0105, supports_vision: true }
          ]);
        });
    });

    setProjects([
      { id: 'proj-1', name: 'AI Engineering Research', created_at: new Date().toISOString() },
      { id: 'proj-2', name: 'Client Deliverables', created_at: new Date().toISOString() },
      { id: 'proj-3', name: 'Personal', created_at: new Date().toISOString() }
    ]);

    fetchFilesFromAPI();
  }, []);

  const fetchFilesFromAPI = async () => {
    const headers = await getAuthHeaders();
    fetch(`${API_BASE_URL}/api/v1/files?project_id=proj-1`, { headers })
      .then((res) => res.json())
      .then((data) => {
        if (Array.isArray(data) && data.length > 0) {
          setFiles(data);
          setSelectedFile((prev) => {
            if (!prev) {
              return data[0];
            }
            const stillExists = data.find((f: FileItem) => f.id === prev.id);
            return stillExists || data[0];
          });
        } else {
          setFiles([]);
        }
      })
      .catch(() => {
        const defaultFiles: FileItem[] = [
          { id: 'file-101', project_id: 'proj-1', filename: 'LLM_Multimodal_RAG_Architecture.pdf', file_type: 'pdf', file_size_bytes: 4200000, status: 'completed', is_favorite: true, created_at: new Date().toISOString() },
          { id: 'file-102', project_id: 'proj-1', filename: 'System_Architecture_Diagram.png', file_type: 'image', file_size_bytes: 1500000, status: 'completed', is_favorite: false, created_at: new Date().toISOString() }
        ];
        setFiles(defaultFiles);
        setSelectedFile(defaultFiles[0]);
      });
  };

  const pollKnowledgeBase = async (fileId: string, onComplete?: () => void) => {
    const headers = await getAuthHeaders();
    const checkOnce = async (): Promise<KnowledgeBaseStatus | null> => {
      try {
        const res = await fetch(`${API_BASE_URL}/api/v1/files/${fileId}/status`, { headers });
        if (!res.ok) return null;
        const st: KnowledgeBaseStatus = await res.json();
        setKbStatus(st);
        return st;
      } catch {
        return null;
      }
    };

    const initial = await checkOnce();
    if (!initial) return;
    if (initial.status === 'completed') {
      if (onComplete) onComplete();
      return;
    }
    if (initial.status === 'failed') return;

    const timer = setInterval(async () => {
      const st = await checkOnce();
      if (!st || st.status === 'completed' || st.status === 'failed') {
        clearInterval(timer);
        if (st?.status === 'completed' && onComplete) {
          onComplete();
        }
      }
    }, 2500);
  };

  useEffect(() => {
    if (selectedFile?.id && !selectedFile.id.startsWith('file-10')) {
      pollKnowledgeBase(selectedFile.id);
    } else {
      setKbStatus(null);
    }
  }, [selectedFile?.id]);

  const handleRetryKB = async (fileId: string) => {
    const headers = await getAuthHeaders();
    await fetch(`${API_BASE_URL}/api/v1/files/${fileId}/knowledge-base/retry`, {
      method: 'POST',
      headers,
    });
    pollKnowledgeBase(fileId);
  };

  const loadSummaryForFile = async (
    fileId: string,
    modelId: string,
    customTypes: string[] = ['medium'],
    replaceAll: boolean = customTypes.length > 1,
    forceRegenerate: boolean = false
  ) => {
    setIsLoadingSummary(true);
    setSummaryError(null);
    if (replaceAll) {
      setSummaries([]);
      setSummaryCoverage(null);
    }
    try {
      const headers = await getAuthHeaders({ 'Content-Type': 'application/json' });
      const res = await fetch(`${API_BASE_URL}/api/v1/summarize`, {
        method: 'POST',
        headers,
        body: JSON.stringify({
          file_id: fileId,
          summary_types: customTypes,
          model_id: modelId,
          force_regenerate: forceRegenerate,
        })
      });
      const data = await res.json().catch(() => ({}));
      if (!res.ok) {
        throw new Error(data?.detail || `Server returned ${res.status}`);
      }
      if (data.kb_status) {
        setKbStatus(data.kb_status);
        if (data.kb_status.status === 'queued' || data.kb_status.status === 'pending' || data.kb_status.status === 'processing') {
          pollKnowledgeBase(fileId, () => loadSummaryForFile(fileId, modelId, customTypes, replaceAll, forceRegenerate));
          return;
        }
      }
      if (data.coverage) {
        setSummaryCoverage(data.coverage);
      }
      if (Array.isArray(data.summaries)) {
        setSummaries((prev) => {
          if (replaceAll) return data.summaries;
          const map = new Map<string, SummaryItem>();
          prev.forEach((s) => map.set(s.summary_type, s));
          data.summaries.forEach((s: SummaryItem) => map.set(s.summary_type, s));
          return Array.from(map.values());
        });
      }
    } catch (err: any) {
      setSummaryError(err?.message || 'Unable to generate summary. Please check your connection or API keys.');
    } finally {
      setIsLoadingSummary(false);
    }
  };

  const handleSendMessage = async (text: string, useFullContext: boolean = false, useFileContext: boolean = true) => {
    const userMsg: ChatMessage = {
      id: `user-${Date.now()}`,
      sender: 'user',
      content: text,
      created_at: new Date().toISOString()
    };
    setChatMessages((prev) => [...prev, userMsg]);
    setIsLoadingChat(true);

    try {
      const headers = await getAuthHeaders({ 'Content-Type': 'application/json' });
      const res = await fetch(`${API_BASE_URL}/api/v1/chat`, {
        method: 'POST',
        headers,
        body: JSON.stringify({
          chat_id: 'chat-101',
          message: text,
          model_id: selectedModel,
          file_id: useFileContext ? selectedFile?.id : null,
          use_full_context: useFullContext
        })
      });
      const data = await res.json().catch(() => ({}));
      if (!res.ok) {
        throw new Error(data?.detail || `Chat request failed (${res.status})`);
      }
      setChatMessages((prev) => [...prev, data]);
    } catch (err: any) {
      const errMsg: ChatMessage = {
        id: `bot-${Date.now()}`,
        sender: 'assistant',
        content: `**Error:** ${err?.message || 'Unable to reach the AI chat service.'}`,
        model_name: selectedModel,
        created_at: new Date().toISOString()
      };
      setChatMessages((prev) => [...prev, errMsg]);
    } finally {
      setIsLoadingChat(false);
    }
  };

  const handleUploadSuccess = (newFile: FileItem) => {
    setFiles((prev) => [newFile, ...prev]);
    setSelectedFile(newFile);
    setSummaries([]);
    setSummaryCoverage(null);
    setSummaryError(null);
    setTimeout(() => fetchFilesFromAPI(), 1000);
  };

  const WorkspaceView = (
    <>
      <SEO
        title="Workspace — SummaMind Studio"
        description="Analyze your documents with SummaMind Studio's AI Workspace. Upload PDFs, images, audio, or URLs and receive grounded summaries, tables, quizzes, and cited RAG answers."
        canonicalUrl="https://www.summamind.shop/workspace"
      />
      <WorkspacePage
        currentUser={currentUser}
        onOpenLogin={() => navigate('/login')}
        onLogout={() => {
          setCurrentUser(null);
          localStorage.removeItem('custom_user');
          localStorage.removeItem('auth_token');
        }}
        models={models}
        selectedModel={selectedModel}
        onSelectModel={(modelId) => {
          setSelectedModel(modelId);
        }}
        files={files}
        selectedFile={selectedFile}
        onSelectFile={(f) => {
          setSelectedFile(f);
          setSummaries([]);
          setSummaryCoverage(null);
          setSummaryError(null);
        }}
        onOpenUpload={() => setIsUploadOpen(true)}
        summaries={summaries}
        summaryCoverage={summaryCoverage}
        kbStatus={kbStatus}
        onRetryKB={() => selectedFile && handleRetryKB(selectedFile.id)}
        isLoadingSummary={isLoadingSummary}
        summaryError={summaryError}
        onGenerateNewTypes={(types, forceRegenerate) => {
          if (selectedFile) loadSummaryForFile(selectedFile.id, selectedModel, types, false, forceRegenerate);
        }}
        chatMessages={chatMessages}
        isLoadingChat={isLoadingChat}
        onSendMessage={handleSendMessage}
        isDark={isDark}
        onToggleTheme={() => setIsDark(!isDark)}
      />
    </>
  );

  if (isWorkspaceRoute) {
    return (
      <>
        {WorkspaceView}
        <UploadModal
          isOpen={isUploadOpen}
          onClose={() => setIsUploadOpen(false)}
          onUploadSuccess={handleUploadSuccess}
          projectId={selectedProject}
        />
        <LoginModal
          isOpen={isLoginOpen}
          onClose={() => setIsLoginOpen(false)}
          apiBaseUrl={API_BASE_URL}
          onLoginSuccess={handleAuthSuccess}
        />
      </>
    );
  }

  return (
    <div className="shell" style={{ display: 'flex', flexDirection: 'column', minHeight: '100vh' }}>
      {/* Header Bar */}
      <Header
        currentUser={currentUser}
        onOpenLogin={() => navigate('/login')}
        onLogout={() => { 
          setCurrentUser(null); 
          localStorage.removeItem('custom_user');
          localStorage.removeItem('auth_token');
        }}
        isDark={isDark}
        onToggleTheme={() => setIsDark(!isDark)}
        models={models}
        selectedModel={selectedModel}
        onSelectModel={(modelId) => {
          setSelectedModel(modelId);
        }}
        files={files}
        selectedFile={selectedFile}
        onSelectFile={(f) => {
          setSelectedFile(f);
          setSummaries([]);
          setSummaryCoverage(null);
          setSummaryError(null);
        }}
        onOpenUpload={() => setIsUploadOpen(true)}
      />

      <div style={{ flex: 1 }}>
        <Routes>
          <Route 
            path="/" 
            element={
              <LandingPage
                onEnterWorkspace={() => navigate('/workspace')}
                onOpenLogin={() => navigate('/login')}
                isLoggedIn={currentUser !== null}
              />
            } 
          />
          <Route 
            path="/login" 
            element={<AuthPage mode="login" apiBaseUrl={API_BASE_URL} onAuthSuccess={handleAuthSuccess} />} 
          />
          <Route 
            path="/sign-up" 
            element={<AuthPage mode="signup" apiBaseUrl={API_BASE_URL} onAuthSuccess={handleAuthSuccess} />} 
          />
          <Route path="/workspace" element={WorkspaceView} />
          <Route path="/about" element={<AboutPage />} />
          <Route path="/contact" element={<ContactPage />} />
          <Route path="/help" element={<HelpCenterPage />} />
          <Route path="/privacy-policy" element={<PrivacyPolicyPage />} />
          <Route path="/terms" element={<TermsPage />} />
          <Route path="/cookies" element={<CookiePolicyPage />} />
        </Routes>
      </div>

      {/* Global Footer */}
      <Footer />

      {/* Multimodal Upload Modal */}
      <UploadModal
        isOpen={isUploadOpen}
        onClose={() => setIsUploadOpen(false)}
        onUploadSuccess={handleUploadSuccess}
        projectId={selectedProject}
      />

      {/* Authentication Login/Register Modal */}
      <LoginModal
        isOpen={isLoginOpen}
        onClose={() => setIsLoginOpen(false)}
        apiBaseUrl={API_BASE_URL}
        onLoginSuccess={handleAuthSuccess}
      />
    </div>
  );
};

export const App: React.FC = () => {
  return (
    <BrowserRouter>
      <AppContent />
    </BrowserRouter>
  );
};
