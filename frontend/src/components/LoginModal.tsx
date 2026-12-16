import React, { useState } from 'react';
import { UserProfile } from './Header';

interface LoginModalProps {
  isOpen: boolean;
  onClose: () => void;
  apiBaseUrl?: string;
  onLoginSuccess?: (user: UserProfile, token?: string) => void;
}

const inputStyle: React.CSSProperties = {
  width: '100%',
  background: 'var(--bg-subtle)',
  border: '1px solid var(--border)',
  borderRadius: '8px',
  padding: '11px 12px',
  color: 'var(--text-primary)',
  fontSize: '14px',
  outline: 'none',
  boxSizing: 'border-box',
  fontFamily: "'Inter', sans-serif",
};

export const LoginModal: React.FC<LoginModalProps> = ({
  isOpen,
  onClose,
  apiBaseUrl = 'http://localhost:8000',
  onLoginSuccess,
}) => {
  const [isRegister, setIsRegister] = useState(false);
  const [name, setName] = useState('');
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [error, setError] = useState<string | null>(null);
  const [isSubmitting, setIsSubmitting] = useState(false);

  if (!isOpen) return null;

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setIsSubmitting(true);

    try {
      const endpoint = isRegister ? '/api/v1/auth/signup' : '/api/v1/auth/login';
      const body = isRegister ? { name, email, password } : { email, password };

      const res = await fetch(`${apiBaseUrl}${endpoint}`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(body),
      });

      const data = await res.json();
      if (!res.ok) {
        setError(data?.detail || 'Authentication failed.');
        setIsSubmitting(false);
        return;
      }

      const displayName = data.user?.full_name || name || email.split('@')[0];
      const userProfile: UserProfile = {
        email: data.user?.email || email,
        name: displayName,
        initials: displayName.slice(0, 2).toUpperCase(),
      };
      if (onLoginSuccess) {
        onLoginSuccess(userProfile, data.access_token);
      }
      onClose();
    } catch {
      setError('Unable to reach the authentication server.');
    } finally {
      setIsSubmitting(false);
    }
  };

  return (
    <div
      className="modal-overlay"
      style={{
        position: 'fixed',
        top: 0,
        left: 0,
        right: 0,
        bottom: 0,
        background: 'rgba(0, 0, 0, 0.75)',
        display: 'flex',
        alignItems: 'center',
        justifyContent: 'center',
        zIndex: 1000,
        backdropFilter: 'blur(4px)',
      }}
      onClick={onClose}
    >
      <div
        onClick={(e) => e.stopPropagation()}
        style={{
          background: 'var(--bg-card)',
          border: '1px solid var(--border)',
          borderRadius: '14px',
          boxShadow: '0 12px 36px rgba(15, 23, 42, 0.18)',
          color: 'var(--text-primary)',
          fontFamily: "'Inter', sans-serif",
          position: 'relative',
          padding: '32px',
          width: '360px',
          textAlign: 'center',
        }}
      >
        <button
          onClick={onClose}
          style={{
            position: 'absolute',
            top: '16px',
            right: '16px',
            background: 'none',
            border: 'none',
            color: 'var(--text-muted)',
            fontSize: '18px',
            cursor: 'pointer',
            zIndex: 10,
          }}
        >
          ✕
        </button>

        <h2
          style={{
            fontSize: '22px',
            color: 'var(--text-primary)',
            marginBottom: '8px',
            fontWeight: 700,
          }}
        >
          {isRegister ? 'Create Account' : 'Welcome Back'}
        </h2>
        <p style={{ fontSize: '13px', color: 'var(--text-muted)', marginBottom: '20px' }}>
          {isRegister
            ? 'Register with your name, email, and password.'
            : 'Sign in with your email and password.'}
        </p>

        {error && (
          <div
            style={{
              background: 'rgba(220, 38, 38, 0.15)',
              border: '1px solid rgba(220, 38, 38, 0.45)',
              color: '#FCA5A5',
              borderRadius: '4px',
              padding: '8px 10px',
              fontSize: '12px',
              marginBottom: '14px',
            }}
          >
            {error}
          </div>
        )}

        <form onSubmit={handleSubmit} style={{ display: 'flex', flexDirection: 'column', gap: '14px' }}>
          {isRegister && (
            <input
              type="text"
              placeholder="Full Name"
              value={name}
              onChange={(e) => setName(e.target.value)}
              style={inputStyle}
              required
            />
          )}
          <input
            type="email"
            placeholder="Email Address"
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            style={inputStyle}
            required
          />
          <input
            type="password"
            placeholder="Password"
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            style={inputStyle}
            minLength={isRegister ? 6 : 1}
            required
          />

          <button
            type="submit"
            disabled={isSubmitting}
            style={{
              background: 'var(--accent)',
              color: '#FFFFFF',
              border: 'none',
              borderRadius: '8px',
              padding: '11px',
              fontSize: '14px',
              fontWeight: 600,
              cursor: isSubmitting ? 'not-allowed' : 'pointer',
              marginTop: '6px',
            }}
          >
            {isSubmitting ? 'Please wait...' : isRegister ? 'Sign Up' : 'Log In'}
          </button>
        </form>

        <div style={{ marginTop: '20px', fontSize: '13px', color: 'var(--text-muted)' }}>
          {isRegister ? 'Already have an account?' : "Don't have an account?"}{' '}
          <span
            onClick={() => {
              setIsRegister(!isRegister);
              setError(null);
            }}
            style={{ color: 'var(--accent)', fontWeight: 600, cursor: 'pointer', textDecoration: 'underline' }}
          >
            {isRegister ? 'Log In' : 'Sign Up'}
          </span>
        </div>
      </div>
    </div>
  );
};
