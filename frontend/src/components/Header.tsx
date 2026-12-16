import React, { useState } from 'react';
import { Link, useLocation } from 'react-router-dom';
import { LLMModel, FileItem } from '../types';
import { Sun, Moon } from 'lucide-react';

export interface UserProfile {
  email: string;
  name: string;
  initials: string;
  imageUrl?: string;
}

interface HeaderProps {
  currentUser: UserProfile | null;
  onOpenLogin: () => void;
  onLogout: () => void;
  isDark?: boolean;
  onToggleTheme?: () => void;

  models: LLMModel[];
  selectedModel: string;
  onSelectModel: (id: string) => void;
  files: FileItem[];
  selectedFile: FileItem | null;
  onSelectFile: (file: FileItem) => void;
  onOpenUpload: () => void;
}

export const Header: React.FC<HeaderProps> = ({
  currentUser,
  onOpenLogin,
  onLogout,
  isDark = false,
  onToggleTheme,
}) => {
  const [menuOpen, setMenuOpen] = useState(false);
  const location = useLocation();

  const getLinkStyle = (path: string): React.CSSProperties => {
    const isActive = location.pathname === path;
    return {
      color: isActive ? 'var(--accent)' : 'var(--text-muted)',
      fontFamily: "'Inter', sans-serif",
      fontSize: '14px',
      fontWeight: isActive ? 600 : 500,
      textDecoration: 'none',
      borderBottom: isActive ? '2px solid var(--accent)' : '2px solid transparent',
      paddingBottom: '2px',
      transition: 'color 0.15s ease',
    };
  };

  return (
    <header
      style={{
        display: 'flex',
        justifyContent: 'space-between',
        alignItems: 'center',
        width: '100%',
        flexWrap: 'wrap',
        gap: '16px',
        paddingBottom: '20px',
        marginBottom: '28px',
        borderBottom: '1px solid var(--border)',
        fontFamily: "'Inter', sans-serif",
      }}
    >
      <Link to="/" style={{ display: 'flex', alignItems: 'center', gap: '12px', textDecoration: 'none' }}>
        <img
          src="/logo.png"
          alt="SummaMind Logo"
          style={{
            width: '38px',
            height: '38px',
            borderRadius: '10px',
            objectFit: 'cover',
          }}
        />
        <div>
          <div style={{ fontSize: '18px', fontWeight: 700, color: 'var(--text-primary)', letterSpacing: '-0.01em' }}>
            SummaMind
          </div>
          <div style={{ fontSize: '12px', color: 'var(--text-muted)' }}>
            Multimodal Document Intelligence
          </div>
        </div>
      </Link>

      <nav style={{ display: 'flex', gap: '20px', alignItems: 'center', flexWrap: 'wrap' }}>
        <Link to="/" style={getLinkStyle('/')}>Home</Link>
        <Link to="/about" style={getLinkStyle('/about')}>About</Link>
        <Link to="/help" style={getLinkStyle('/help')}>Help</Link>
        <Link to="/contact" style={getLinkStyle('/contact')}>Contact</Link>
        <Link to="/workspace" style={getLinkStyle('/workspace')}>Workspace</Link>
      </nav>

      <div style={{ display: 'flex', alignItems: 'center', gap: '10px' }}>
        {onToggleTheme && (
          <button
            type="button"
            onClick={onToggleTheme}
            title={isDark ? 'Switch to light mode' : 'Switch to dark mode'}
            style={{
              padding: '8px 10px',
              borderRadius: '8px',
              border: '1px solid var(--border)',
              background: 'var(--bg-card)',
              color: 'var(--text-primary)',
              cursor: 'pointer',
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'center',
            }}
          >
            {isDark ? <Sun size={16} /> : <Moon size={16} />}
          </button>
        )}

        {currentUser ? (
          <div style={{ position: 'relative' }}>
            <button
              type="button"
              onClick={() => setMenuOpen(!menuOpen)}
              style={{
                width: '38px',
                height: '38px',
                borderRadius: '50%',
                background: 'var(--accent)',
                color: '#FFFFFF',
                fontWeight: 700,
                fontSize: '13px',
                border: 'none',
                cursor: 'pointer',
              }}
            >
              {currentUser.initials}
            </button>

            {menuOpen && (
              <div
                style={{
                  position: 'absolute',
                  right: 0,
                  top: '120%',
                  background: 'var(--bg-card)',
                  border: '1px solid var(--border)',
                  borderRadius: '10px',
                  padding: '12px',
                  width: '200px',
                  boxShadow: '0 10px 25px rgba(15, 23, 42, 0.12)',
                  zIndex: 100,
                }}
              >
                <div style={{ fontWeight: 600, fontSize: '13.5px', color: 'var(--text-primary)' }}>
                  {currentUser.name}
                </div>
                <div style={{ fontSize: '12px', color: 'var(--text-muted)', marginBottom: '10px', wordBreak: 'break-all' }}>
                  {currentUser.email}
                </div>
                <button
                  type="button"
                  onClick={() => {
                    setMenuOpen(false);
                    onLogout();
                  }}
                  style={{
                    width: '100%',
                    padding: '8px',
                    borderRadius: '6px',
                    border: '1px solid var(--border)',
                    background: 'var(--bg-subtle)',
                    color: 'var(--text-primary)',
                    fontSize: '13px',
                    fontWeight: 500,
                    cursor: 'pointer',
                  }}
                >
                  Log Out
                </button>
              </div>
            )}
          </div>
        ) : (
          <button
            type="button"
            onClick={onOpenLogin}
            style={{
              padding: '8px 16px',
              borderRadius: '8px',
              border: 'none',
              background: 'var(--accent)',
              color: '#FFFFFF',
              fontSize: '13.5px',
              fontWeight: 600,
              cursor: 'pointer',
            }}
          >
            Log In
          </button>
        )}
      </div>
    </header>
  );
};
