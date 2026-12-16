import React, { useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { UserProfile } from './Header';

interface AuthPageProps {
  mode: 'login' | 'signup';
  apiBaseUrl: string;
  onAuthSuccess: (user: UserProfile, token: string) => void;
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

export const AuthPage: React.FC<AuthPageProps> = ({ mode, apiBaseUrl, onAuthSuccess }) => {
  const navigate = useNavigate();
  const isSignUp = mode === 'signup';

  const [name, setName] = useState('');
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [error, setError] = useState<string | null>(null);
  const [isSubmitting, setIsSubmitting] = useState(false);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setIsSubmitting(true);

    try {
      const endpoint = isSignUp ? '/api/v1/auth/signup' : '/api/v1/auth/login';
      const body = isSignUp ? { name, email, password } : { email, password };

      const res = await fetch(`${apiBaseUrl}${endpoint}`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(body),
      });

      const data = await res.json();
      if (!res.ok) {
        setError(data?.detail || 'Authentication failed. Please check your credentials.');
        setIsSubmitting(false);
        return;
      }

      const displayName = data.user?.full_name || name || email.split('@')[0];
      const userProfile: UserProfile = {
        email: data.user?.email || email,
        name: displayName,
        initials: displayName.slice(0, 2).toUpperCase(),
      };

      onAuthSuccess(userProfile, data.access_token);
      navigate('/workspace');
    } catch {
      setError('Unable to reach the authentication server. Please try again.');
    } finally {
      setIsSubmitting(false);
    }
  };

  return (
    <div
      style={{
        minHeight: '68vh',
        display: 'flex',
        alignItems: 'center',
        justifyContent: 'center',
        padding: '40px 16px',
      }}
    >
      <div
        style={{
          background: 'var(--bg-card)',
          border: '1px solid var(--border)',
          borderRadius: '14px',
          boxShadow: '0 4px 20px rgba(15, 23, 42, 0.06)',
          padding: '36px 32px',
          width: '100%',
          maxWidth: '400px',
          color: 'var(--text-primary)',
          fontFamily: "'Inter', sans-serif",
        }}
      >
        <h1
          style={{
            fontSize: '24px',
            color: 'var(--text-primary)',
            margin: '0 0 8px 0',
            fontWeight: 700,
            textAlign: 'center',
          }}
        >
          {isSignUp ? 'Create Account' : 'Welcome Back'}
        </h1>
        <p style={{ fontSize: '13.5px', color: 'var(--text-muted)', marginBottom: '24px', textAlign: 'center' }}>
          {isSignUp
            ? 'Register with your name, email, and password.'
            : 'Sign in with your email and password to enter the workspace.'}
        </p>

        {error && (
          <div
            style={{
              background: 'rgba(239, 68, 68, 0.1)',
              border: '1px solid rgba(239, 68, 68, 0.35)',
              color: '#DC2626',
              borderRadius: '8px',
              padding: '10px 12px',
              fontSize: '13px',
              marginBottom: '16px',
            }}
          >
            {error}
          </div>
        )}

        <form onSubmit={handleSubmit} style={{ display: 'flex', flexDirection: 'column', gap: '14px' }}>
          {isSignUp && (
            <div>
              <label style={{ display: 'block', fontSize: '12.5px', fontWeight: 500, color: 'var(--text-secondary)', marginBottom: '6px' }}>
                Name
              </label>
              <input
                type="text"
                placeholder="Full Name"
                value={name}
                onChange={(e) => setName(e.target.value)}
                style={inputStyle}
                required
              />
            </div>
          )}

          <div>
            <label style={{ display: 'block', fontSize: '12.5px', fontWeight: 500, color: 'var(--text-secondary)', marginBottom: '6px' }}>
              Email
            </label>
            <input
              type="email"
              placeholder="Email Address"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              style={inputStyle}
              required
            />
          </div>

          <div>
            <label style={{ display: 'block', fontSize: '12.5px', fontWeight: 500, color: 'var(--text-secondary)', marginBottom: '6px' }}>
              Password
            </label>
            <input
              type="password"
              placeholder={isSignUp ? 'Create Password (min 6 chars)' : 'Password'}
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              style={inputStyle}
              minLength={isSignUp ? 6 : 1}
              required
            />
          </div>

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
              opacity: isSubmitting ? 0.7 : 1,
              marginTop: '6px',
            }}
          >
            {isSubmitting ? 'Please wait...' : isSignUp ? 'Sign Up' : 'Log In'}
          </button>
        </form>

        <div style={{ marginTop: '20px', fontSize: '13px', color: 'var(--text-muted)', textAlign: 'center' }}>
          {isSignUp ? 'Already have an account?' : "Don't have an account?"}{' '}
          <Link
            to={isSignUp ? '/login' : '/sign-up'}
            style={{ color: 'var(--accent)', fontWeight: 600, textDecoration: 'underline' }}
          >
            {isSignUp ? 'Log In' : 'Sign Up'}
          </Link>
        </div>
      </div>
    </div>
  );
};
