import React from 'react';
import { Link } from 'react-router-dom';

export const Footer: React.FC = () => {
  return (
    <footer
      style={{
        background: 'var(--bg-card)',
        borderTop: '1px solid var(--border)',
        padding: '48px 24px 36px 24px',
        marginTop: '64px',
        color: 'var(--text-primary)',
        fontFamily: "'Inter', sans-serif",
      }}
    >
      <div style={{ maxWidth: '1120px', margin: '0 auto' }}>
        <div
          style={{
            display: 'grid',
            gridTemplateColumns: 'repeat(auto-fit, minmax(220px, 1fr))',
            gap: '36px',
            marginBottom: '36px',
          }}
        >
          {/* Column 1: Brand Info */}
          <div>
            <div style={{ display: 'flex', alignItems: 'center', gap: '10px', marginBottom: '12px' }}>
              <img
                src="/logo.png"
                alt="SummaMind Logo"
                style={{
                  width: '32px',
                  height: '32px',
                  borderRadius: '8px',
                  objectFit: 'cover',
                }}
              />
              <span style={{ fontSize: '18px', color: 'var(--text-primary)', fontWeight: 700 }}>
                SummaMind
              </span>
            </div>
            <p style={{ fontSize: '13px', lineHeight: '1.6', color: 'var(--text-muted)', margin: 0 }}>
              Multimodal document intelligence workspace. Synthesize reports, syllabi, PDFs, images, and audio into grounded knowledge with citation transparency.
            </p>
          </div>

          {/* Column 2: Navigation */}
          <div>
            <h4 style={{ fontSize: '13px', textTransform: 'uppercase', letterSpacing: '0.05em', color: 'var(--text-primary)', marginTop: 0, marginBottom: '14px', fontWeight: 600 }}>
              Navigation
            </h4>
            <ul style={{ listStyle: 'none', padding: 0, margin: 0, display: 'flex', flexDirection: 'column', gap: '10px', fontSize: '13.5px' }}>
              <li><Link to="/" style={{ color: 'var(--text-muted)', textDecoration: 'none' }}>Home & Overview</Link></li>
              <li><Link to="/about" style={{ color: 'var(--text-muted)', textDecoration: 'none' }}>About Us</Link></li>
              <li><Link to="/workspace" style={{ color: 'var(--text-muted)', textDecoration: 'none' }}>Workspace</Link></li>
            </ul>
          </div>

          {/* Column 3: Support & Help */}
          <div>
            <h4 style={{ fontSize: '13px', textTransform: 'uppercase', letterSpacing: '0.05em', color: 'var(--text-primary)', marginTop: 0, marginBottom: '14px', fontWeight: 600 }}>
              Support
            </h4>
            <ul style={{ listStyle: 'none', padding: 0, margin: 0, display: 'flex', flexDirection: 'column', gap: '10px', fontSize: '13.5px' }}>
              <li><Link to="/help" style={{ color: 'var(--text-muted)', textDecoration: 'none' }}>Help Center & FAQs</Link></li>
              <li><Link to="/contact" style={{ color: 'var(--text-muted)', textDecoration: 'none' }}>Contact Us</Link></li>
              <li><a href="mailto:support@summamind.shop" style={{ color: 'var(--accent)', textDecoration: 'none', fontWeight: 500 }}>support@summamind.shop</a></li>
            </ul>
          </div>

          {/* Column 4: Legal & Privacy */}
          <div>
            <h4 style={{ fontSize: '13px', textTransform: 'uppercase', letterSpacing: '0.05em', color: 'var(--text-primary)', marginTop: 0, marginBottom: '14px', fontWeight: 600 }}>
              Legal & Policy
            </h4>
            <ul style={{ listStyle: 'none', padding: 0, margin: 0, display: 'flex', flexDirection: 'column', gap: '10px', fontSize: '13.5px' }}>
              <li><Link to="/privacy-policy" style={{ color: 'var(--text-muted)', textDecoration: 'none' }}>Privacy Policy</Link></li>
              <li><Link to="/terms" style={{ color: 'var(--text-muted)', textDecoration: 'none' }}>Terms & Conditions</Link></li>
              <li><Link to="/cookies" style={{ color: 'var(--text-muted)', textDecoration: 'none' }}>Cookie Policy</Link></li>
            </ul>
          </div>
        </div>

        <div
          style={{
            borderTop: '1px solid var(--border)',
            paddingTop: '20px',
            display: 'flex',
            justifyContent: 'space-between',
            alignItems: 'center',
            flexWrap: 'wrap',
            gap: '12px',
            fontSize: '12.5px',
            color: 'var(--text-muted)',
          }}
        >
          <span>© {new Date().getFullYear()} SummaMind Studio. All rights reserved.</span>
          <span>TLS 1.3 Secured · Clean Study Workspace</span>
        </div>
      </div>
    </footer>
  );
};
