import React, { useState, useRef } from 'react';

interface UploadModalProps {
  isOpen: boolean;
  onClose: () => void;
  onUploadSuccess: (newFile: any) => void;
  projectId: string;
}

const getApiBaseUrl = () => {
  if (typeof window !== 'undefined' && (window.location.hostname === 'localhost' || window.location.hostname === '127.0.0.1')) {
    return 'http://localhost:8000';
  }
  return import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000';
};

const API_BASE_URL = getApiBaseUrl();

export const UploadModal: React.FC<UploadModalProps> = ({
  isOpen,
  onClose,
  onUploadSuccess,
  projectId
}) => {
  const [activeTab, setActiveTab] = useState<'file' | 'url' | 'text'>('file');
  const [dragActive, setDragActive] = useState(false);
  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const [urlInput, setUrlInput] = useState('');
  const [textInput, setTextInput] = useState('');
  const [isUploading, setIsUploading] = useState(false);
  const fileInputRef = useRef<HTMLInputElement>(null);

  if (!isOpen) return null;

  const handleDrag = (e: React.DragEvent) => {
    e.preventDefault();
    e.stopPropagation();
    if (e.type === 'dragenter' || e.type === 'dragover') {
      setDragActive(true);
    } else if (e.type === 'dragleave') {
      setDragActive(false);
    }
  };

  const handleDrop = (e: React.DragEvent) => {
    e.preventDefault();
    e.stopPropagation();
    setDragActive(false);
    if (e.dataTransfer.files && e.dataTransfer.files[0]) {
      setSelectedFile(e.dataTransfer.files[0]);
    }
  };

  const handleFileChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    if (e.target.files && e.target.files[0]) {
      setSelectedFile(e.target.files[0]);
    }
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setIsUploading(true);

    const token = localStorage.getItem('auth_token');
    const authHeader = token ? `Bearer ${token}` : 'Bearer demo_user_token_9999';

    let type: 'pdf' | 'image' | 'video' | 'audio' | 'url' | 'text' = 'pdf';
    let name = 'Document';
    let size = 1200;

    if (activeTab === 'file' && selectedFile) {
      name = selectedFile.name;
      size = selectedFile.size;
      const fileType = selectedFile.type.toLowerCase();
      if (fileType.includes('image')) type = 'image';
      else if (fileType.includes('video')) type = 'video';
      else if (fileType.includes('audio') || fileType.includes('mp3') || fileType.includes('wav')) type = 'audio';
      else if (fileType.includes('pdf')) type = 'pdf';
    } else if (activeTab === 'url') {
      type = 'url';
      name = urlInput || 'https://arxiv.org/abs/paper';
    } else if (activeTab === 'text') {
      type = 'text';
      name = 'Pasted_Manuscript.txt';
      size = textInput.length;
    }

    // Call API upload
    const formData = new FormData();
    if (activeTab === 'file' && selectedFile) {
      formData.append('file', selectedFile);
    }
    formData.append('project_id', projectId);
    formData.append('file_type', type);
    if (urlInput) formData.append('source_url', urlInput);
    if (textInput) formData.append('text_content', textInput);

    fetch(`${API_BASE_URL}/api/v1/files/upload`, {
      method: 'POST',
      headers: {
        'Authorization': authHeader
      },
      body: formData
    })
      .then((res) => {
        if (!res.ok) {
          return res.json().then((err) => {
            throw new Error(err.detail || `Upload failed with status ${res.status}`);
          });
        }
        return res.json();
      })
      .then((data) => {
        setIsUploading(false);
        onUploadSuccess(data);
        onClose();
      })
      .catch((err) => {
        setIsUploading(false);
        // Show error to the user so they know the upload didn't persist
        alert(`Upload error: ${err.message || 'Could not save file. Please check the backend connection.'}`);
        console.error('Upload failed:', err);
      });
  };

  return (
    <div
      style={{
        position: 'fixed',
        inset: 0,
        zIndex: 50,
        display: 'flex',
        alignItems: 'center',
        justifyContent: 'center',
        background: 'rgba(9, 14, 13, 0.85)',
        backdropFilter: 'blur(8px)',
        padding: '16px'
      }}
    >
      <div
          style={{
            width: '100%',
            maxWidth: '560px',
            background: 'var(--bg-card)',
            border: '1px solid var(--border)',
            borderRadius: '14px',
            boxShadow: '0 20px 50px rgba(15, 23, 42, 0.25)',
            overflow: 'hidden',
            fontFamily: "'Inter', sans-serif",
          }}
      >
        {/* Modal Head */}
        <div
          style={{
            padding: '16px 20px',
            borderBottom: '1px solid var(--border)',
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'between'
          }}
          className="flex justify-between"
        >
          <div className="flex items-center gap-2">
            <span style={{ fontSize: '20px' }}>📥</span>
            <span
              style={{ fontSize: '17px', fontWeight: 700, color: 'var(--text-primary)' }}
            >
              Add New Document Source
            </span>
          </div>
          <button
            onClick={onClose}
            style={{
              background: 'none',
              border: 'none',
              color: 'var(--text-muted)',
              fontSize: '18px',
              cursor: 'pointer'
            }}
          >
            ✕
          </button>
        </div>

        {/* Tab Selection */}
        <div
          style={{
            display: 'flex',
            background: 'var(--bg-subtle)',
            borderBottom: '1px solid var(--border)',
            padding: '4px'
          }}
        >
          <button
            onClick={() => setActiveTab('file')}
            style={{
              flex: 1,
              padding: '10px',
              border: 'none',
              borderRadius: '6px',
              background: activeTab === 'file' ? 'var(--bg-card)' : 'transparent',
              color: activeTab === 'file' ? 'var(--accent)' : 'var(--text-muted)',
              fontWeight: 600,
              fontSize: '12px',
              cursor: 'pointer'
            }}
          >
            📁 UPLOAD FILE / IMAGE
          </button>
          <button
            onClick={() => {
              setActiveTab('url');
              setSelectedFile(null);
            }}
            style={{
              flex: 1,
              padding: '10px',
              border: 'none',
              borderRadius: '6px',
              background: activeTab === 'url' ? 'var(--bg-card)' : 'transparent',
              color: activeTab === 'url' ? 'var(--accent)' : 'var(--text-muted)',
              fontWeight: 600,
              fontSize: '12px',
              cursor: 'pointer'
            }}
          >
            🔗 WEB LINK / URL
          </button>
          <button
            onClick={() => {
              setActiveTab('text');
              setSelectedFile(null);
            }}
            style={{
              flex: 1,
              padding: '10px',
              border: 'none',
              borderRadius: '6px',
              background: activeTab === 'text' ? 'var(--bg-card)' : 'transparent',
              color: activeTab === 'text' ? 'var(--accent)' : 'var(--text-muted)',
              fontWeight: 600,
              fontSize: '12px',
              cursor: 'pointer'
            }}
          >
            ✍️ PLAIN TEXT
          </button>
        </div>

        {/* Form Body */}
        <form onSubmit={handleSubmit} style={{ padding: '24px' }}>
          {activeTab === 'file' && (
            <div
              onDragEnter={handleDrag}
              onDragOver={handleDrag}
              onDragLeave={handleDrag}
              onDrop={handleDrop}
              onClick={() => fileInputRef.current?.click()}
              style={{
                border: dragActive ? '2px dashed var(--accent)' : '2px dashed var(--border)',
                background: dragActive ? 'var(--accent-soft)' : 'var(--bg-subtle)',
                borderRadius: '10px',
                padding: '36px 20px',
                textAlign: 'center',
                cursor: 'pointer'
              }}
            >
              <input
                type="file"
                ref={fileInputRef}
                onChange={handleFileChange}
                style={{ display: 'none' }}
                accept="application/pdf,image/*,audio/*,video/*,text/plain"
              />

              {selectedFile ? (
                <div style={{ display: 'flex', flexDirection: 'column', alignItems: 'center', gap: '8px' }}>
                  <span style={{ fontSize: '32px' }}>✅</span>
                  <span className="mono" style={{ fontSize: '13.5px', color: 'var(--text-primary)', fontWeight: 'bold' }}>
                    {selectedFile.name}
                  </span>
                  <span className="mono" style={{ fontSize: '11px', color: 'var(--text-muted)' }}>
                    {(selectedFile.size / 1024 / 1024).toFixed(2)} MB
                  </span>
                </div>
              ) : (
                <div style={{ display: 'flex', flexDirection: 'column', alignItems: 'center', gap: '10px' }}>
                  <span style={{ fontSize: '32px' }}>📂</span>
                  <div>
                    <span style={{ fontSize: '13.5px', fontWeight: 600, color: 'var(--text-primary)', display: 'block' }}>
                      Drag and drop your file here
                    </span>
                    <span style={{ fontSize: '11.5px', color: 'var(--text-muted)', display: 'block', marginTop: '4px' }}>
                      Supports PDFs, PNG, JPG, MP3, WAV, MP4 (Up to 50MB)
                    </span>
                  </div>
                  <button
                    type="button"
                    style={{
                      background: 'var(--bg-card)',
                      border: '1px solid var(--border)',
                      padding: '6px 16px',
                      color: 'var(--accent)',
                      fontSize: '12px',
                      fontWeight: 600,
                      borderRadius: '6px',
                      marginTop: '4px',
                      cursor: 'pointer'
                    }}
                  >
                    Browse Files
                  </button>
                </div>
              )}
            </div>
          )}

          {activeTab === 'url' && (
            <div style={{ display: 'flex', flexDirection: 'column', gap: '8px' }}>
              <label style={{ fontSize: '12px', color: 'var(--text-muted)', fontWeight: 600 }}>
                WEB ADDRESS / URL SOURCE
              </label>
              <input
                type="url"
                required
                placeholder="https://example.com/article or https://youtube.com/watch?v=..."
                value={urlInput}
                onChange={(e) => setUrlInput(e.target.value)}
                style={{
                  background: 'var(--bg-subtle)',
                  border: '1px solid var(--border)',
                  color: 'var(--text-primary)',
                  padding: '12px 14px',
                  borderRadius: '8px',
                  fontSize: '13.5px',
                  outline: 'none'
                }}
              />
              <span style={{ fontSize: '11.5px', color: 'var(--text-muted)', lineHeight: '1.4' }}>
                Extracts page text and prepares it for summarization and Q&amp;A.
              </span>
            </div>
          )}

          {activeTab === 'text' && (
            <div style={{ display: 'flex', flexDirection: 'column', gap: '8px' }}>
              <label style={{ fontSize: '12px', color: 'var(--text-muted)', fontWeight: 600 }}>
                RAW TEXT / NOTES
              </label>
              <textarea
                rows={6}
                required
                placeholder="Paste raw notes, document body text, or script transcripts here..."
                value={textInput}
                onChange={(e) => setTextInput(e.target.value)}
                style={{
                  background: 'var(--bg-subtle)',
                  border: '1px solid var(--border)',
                  color: 'var(--text-primary)',
                  padding: '12px 14px',
                  borderRadius: '8px',
                  fontSize: '13.5px',
                  outline: 'none',
                  fontFamily: "'Inter', sans-serif",
                  resize: 'none'
                }}
              />
            </div>
          )}

          {/* Data Retention Notice */}
          <div style={{ marginTop: '16px', fontSize: '11.5px', color: 'var(--text-muted)', display: 'flex', alignItems: 'center', gap: '6px' }}>
            <span>🔒</span>
            <span>Uploaded files and related processing data are automatically deleted after 15 days.</span>
          </div>

          {/* Action Row */}
          <div
            style={{
              marginTop: '16px',
              borderTop: '1px solid var(--border)',
              paddingTop: '16px',
              display: 'flex',
              justifyContent: 'flex-end',
              gap: '12px'
            }}
          >
            <button
              type="button"
              onClick={onClose}
              style={{
                background: 'transparent',
                border: '1px solid var(--border)',
                borderRadius: '8px',
                padding: '8px 16px',
                color: 'var(--text-muted)',
                fontSize: '13px',
                fontWeight: 600,
                cursor: 'pointer'
              }}
            >
              Cancel
            </button>
            <button
              type="submit"
              disabled={isUploading || (activeTab === 'file' && !selectedFile)}
              style={{
                background: 'var(--accent)',
                color: '#FFFFFF',
                border: 'none',
                borderRadius: '8px',
                padding: '8px 18px',
                fontSize: '13px',
                fontWeight: 600,
                cursor: isUploading || (activeTab === 'file' && !selectedFile) ? 'not-allowed' : 'pointer',
                opacity: isUploading || (activeTab === 'file' && !selectedFile) ? 0.5 : 1
              }}
            >
              {isUploading ? 'Uploading...' : 'Upload & Summarize'}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
};
