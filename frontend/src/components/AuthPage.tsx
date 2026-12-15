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
  background: '#1C2F2B',
  border: '1px solid var(--border)',
  borderRadius: '4px',
  padding: '12px',
  color: '#EDE6D6',
  fontSize: '14px',
  outline: 'none',
  boxSizing: 'border-box',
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
        minHeight: '72vh',
        display: 'flex',
        alignItems: 'center',
        justifyContent: 'center',
        padding: '40px 16px',
      }}
    >
      <div
        style={{
          background: '#152622',
          border: '1px solid var(--border)',
          borderRadius: '8px',
          boxShadow: '0 12px 40px rgba(0,0,0,0.45)',
          padding: '40px 36px',
          width: '100%',
          maxWidth: '400px',
          color: '#EDE6D6',
          fontFamily: "'IBM Plex Sans', sans-serif",
        }}
      >
        <h1
          style={{
            fontFamily: "'Playfair Display', serif",
            fontSize: '28px',
            color: 'var(--gold)',
            margin: '0 0 8px 0',
            fontWeight: 'normal',
            textAlign: 'center',
          }}
        >
          {isSignUp ? 'Create Account' : 'Welcome Back'}
        </h1>
        <p style={{ fontSize: '13px', color: '#7A8E8A', marginBottom: '24px', textAlign: 'center' }}>
          {isSignUp
            ? 'Register your SummaMind account with your name, email, and password.'
            : 'Sign in with your email and password to enter the Reading Room.'}
        </p>

        {error && (
          <div
            style={{
              background: 'rgba(220, 38, 38, 0.15)',
              border: '1px solid rgba(220, 38, 38, 0.45)',
              color: '#FCA5A5',
              borderRadius: '4px',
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
              <label style={{ display: 'block', fontSize: '12px', color: '#A8C3B8', marginBottom: '6px' }}>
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
            <label style={{ display: 'block', fontSize: '12px', color: '#A8C3B8', marginBottom: '6px' }}>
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
            <label style={{ display: 'block', fontSize: '12px', color: '#A8C3B8', marginBottom: '6px' }}>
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
              background: 'var(--gold)',
              color: '#152622',
              border: 'none',
              borderRadius: '4px',
              padding: '12px',
              fontSize: '14px',
              fontWeight: 'bold',
              cursor: isSubmitting ? 'not-allowed' : 'pointer',
              opacity: isSubmitting ? 0.7 : 1,
              marginTop: '8px',
            }}
          >
            {isSubmitting ? 'Please wait...' : isSignUp ? 'Sign Up' : 'Log In'}
          </button>
        </form>

        <div style={{ marginTop: '20px', fontSize: '13px', color: '#7A8E8A', textAlign: 'center' }}>
          {isSignUp ? 'Already have an account?' : "Don't have an account?"}{' '}
          <Link
            to={isSignUp ? '/login' : '/sign-up'}
            style={{ color: 'var(--gold)', textDecoration: 'underline' }}
          >
            {isSignUp ? 'Log In' : 'Sign Up'}
          </Link>
        </div>
      </div>
    </div>
  );
};
