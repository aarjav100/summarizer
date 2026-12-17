import React from 'react';
import ReactMarkdown from 'react-markdown';

interface MarkdownRendererProps {
  content: string;
  isDark?: boolean;
}

type Block =
  | { type: 'markdown'; text: string }
  | { type: 'table'; headers: string[]; rows: string[][] };

function parseBlocks(raw: string): Block[] {
  const lines = raw.split('\n');
  const blocks: Block[] = [];
  let mdBuffer: string[] = [];
  let i = 0;

  const flushMd = () => {
    const text = mdBuffer.join('\n').trim();
    if (text) blocks.push({ type: 'markdown', text });
    mdBuffer = [];
  };

  const splitRow = (line: string): string[] => {
    const trimmed = line.trim().replace(/^\|/, '').replace(/\|$/, '');
    return trimmed.split('|').map((c) => c.trim());
  };

  const isSeparator = (line: string): boolean => {
    const trimmed = line.trim();
    if (!trimmed.includes('|') || !trimmed.includes('-')) return false;
    const cells = splitRow(trimmed);
    return cells.length > 0 && cells.every((c) => /^:?-{2,}:?$/.test(c));
  };

  while (i < lines.length) {
    const line = lines[i];
    const next = lines[i + 1];
    if (line.includes('|') && next !== undefined && isSeparator(next)) {
      flushMd();
      const headers = splitRow(line);
      i += 2;
      const rows: string[][] = [];
      while (i < lines.length && lines[i].trim().startsWith('|') && lines[i].includes('|')) {
        rows.push(splitRow(lines[i]));
        i += 1;
      }
      blocks.push({ type: 'table', headers, rows });
      continue;
    }
    mdBuffer.push(line);
    i += 1;
  }

  flushMd();
  return blocks;
}

export const MarkdownRenderer: React.FC<MarkdownRendererProps> = ({ content, isDark = false }) => {
  const blocks = parseBlocks(content || '');

  const headingColor = isDark ? '#F8FAFC' : '#111827';
  const textColor = isDark ? '#CBD5E1' : '#111827';
  const borderColor = isDark ? '#334155' : '#D8DEE9';
  const tableHeaderBg = isDark ? '#1E293B' : '#EDF2F7';
  const tableStripeBg = isDark ? 'rgba(30, 41, 59, 0.45)' : '#F5F7FA';
  const codeBg = isDark ? '#0F172A' : '#EDF2F7';

  return (
    <div style={{ color: textColor, fontFamily: "'Inter', sans-serif", fontSize: '15px', lineHeight: 1.7 }}>
      {blocks.map((block, idx) => {
        if (block.type === 'table') {
          return (
            <div
              key={idx}
              style={{
                overflowX: 'auto',
                margin: '16px 0',
                border: `1px solid ${borderColor}`,
                borderRadius: '10px',
              }}
            >
              <table
                style={{
                  width: '100%',
                  borderCollapse: 'collapse',
                  fontSize: '13.5px',
                  textAlign: 'left',
                }}
              >
                <thead>
                  <tr style={{ background: tableHeaderBg, borderBottom: `1px solid ${borderColor}` }}>
                    {block.headers.map((h, hIdx) => (
                      <th
                        key={hIdx}
                        style={{
                          padding: '10px 14px',
                          fontWeight: 600,
                          color: headingColor,
                          whiteSpace: 'nowrap',
                        }}
                      >
                        <ReactMarkdown components={{ p: ({ children }) => <>{children}</> }}>{h}</ReactMarkdown>
                      </th>
                    ))}
                  </tr>
                </thead>
                <tbody>
                  {block.rows.map((row, rIdx) => (
                    <tr
                      key={rIdx}
                      style={{
                        background: rIdx % 2 === 1 ? tableStripeBg : 'transparent',
                        borderBottom: rIdx < block.rows.length - 1 ? `1px solid ${borderColor}` : 'none',
                      }}
                    >
                      {block.headers.map((_, cIdx) => (
                        <td
                          key={cIdx}
                          style={{
                            padding: '10px 14px',
                            color: textColor,
                            verticalAlign: 'top',
                          }}
                        >
                          <ReactMarkdown components={{ p: ({ children }) => <>{children}</> }}>
                            {row[cIdx] || ''}
                          </ReactMarkdown>
                        </td>
                      ))}
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          );
        }

        return (
          <ReactMarkdown
            key={idx}
            components={{
              h1: ({ children }) => (
                <h1 style={{ fontSize: '22px', fontWeight: 700, color: headingColor, margin: '20px 0 10px', lineHeight: 1.3 }}>
                  {children}
                </h1>
              ),
              h2: ({ children }) => (
                <h2 style={{ fontSize: '18px', fontWeight: 600, color: headingColor, margin: '20px 0 8px', lineHeight: 1.35 }}>
                  {children}
                </h2>
              ),
              h3: ({ children }) => (
                <h3 style={{ fontSize: '15.5px', fontWeight: 600, color: headingColor, margin: '16px 0 6px', lineHeight: 1.4 }}>
                  {children}
                </h3>
              ),
              p: ({ children }) => <p style={{ margin: '0 0 12px', color: textColor }}>{children}</p>,
              ul: ({ children }) => (
                <ul style={{ margin: '0 0 14px', paddingLeft: '22px', listStyleType: 'disc' }}>{children}</ul>
              ),
              ol: ({ children }) => (
                <ol style={{ margin: '0 0 14px', paddingLeft: '22px', listStyleType: 'decimal' }}>{children}</ol>
              ),
              li: ({ children }) => <li style={{ marginBottom: '6px', color: textColor }}>{children}</li>,
              strong: ({ children }) => <strong style={{ color: headingColor, fontWeight: 600 }}>{children}</strong>,
              blockquote: ({ children }) => (
                <blockquote
                  style={{
                    margin: '12px 0',
                    padding: '10px 16px',
                    borderLeft: '3px solid #146EF5',
                    background: isDark ? 'rgba(20, 110, 245, 0.14)' : '#EAF2FF',
                    borderRadius: '0 8px 8px 0',
                  }}
                >
                  {children}
                </blockquote>
              ),
              code: ({ children, className }) => {
                const isBlock = Boolean(className);
                if (isBlock) {
                  return (
                    <pre
                      style={{
                        background: codeBg,
                        border: `1px solid ${borderColor}`,
                        borderRadius: '8px',
                        padding: '14px',
                        overflowX: 'auto',
                        fontSize: '13px',
                        margin: '12px 0',
                      }}
                    >
                      <code>{children}</code>
                    </pre>
                  );
                }
                return (
                  <code
                    style={{
                      background: codeBg,
                      padding: '2px 6px',
                      borderRadius: '4px',
                      fontSize: '13px',
                    }}
                  >
                    {children}
                  </code>
                );
              },
            }}
          >
            {block.text}
          </ReactMarkdown>
        );
      })}
    </div>
  );
};
