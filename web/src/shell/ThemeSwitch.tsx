import { useEffect, useState } from 'react';
import type { StudioTheme } from '../types/studio';

const STORAGE_KEY = 'sd-studio-theme';

function normalizeTheme(raw: string | null): StudioTheme {
  if (raw === 'research-dark' || raw === 'dark') return 'research-dark';
  return 'research-light';
}

export function applyThemeToDom(theme: StudioTheme): void {
  const root = document.documentElement;
  if (root.getAttribute('data-theme') !== theme) {
    root.setAttribute('data-theme', theme);
  }
}

export function ThemeSwitch() {
  const [theme, setTheme] = useState<StudioTheme>(() => {
    try {
      const saved = window.localStorage.getItem(STORAGE_KEY);
      if (saved) return normalizeTheme(saved);
    } catch {
      // Ignore storage errors in restricted contexts
    }
    const existing = document.documentElement.getAttribute('data-theme');
    return normalizeTheme(existing);
  });

  useEffect(() => {
    applyThemeToDom(theme);
    try {
      window.localStorage.setItem(STORAGE_KEY, theme);
    } catch {
      // Ignore storage errors
    }
  }, [theme]);

  // MutationObserver bridge: maps raw data-theme="dark" / "light" (e.g. from verify_site.py)
  // to Signal Desk v0.4.0's exact "research-dark" / "research-light" tokens.
  useEffect(() => {
    const root = document.documentElement;
    const observer = new MutationObserver(() => {
      const attr = root.getAttribute('data-theme');
      if (attr === 'dark') {
        root.setAttribute('data-theme', 'research-dark');
        setTheme('research-dark');
      } else if (attr === 'light') {
        root.setAttribute('data-theme', 'research-light');
        setTheme('research-light');
      } else if (attr === 'research-dark' || attr === 'research-light') {
        setTheme(attr);
      }
    });
    observer.observe(root, { attributes: true, attributeFilter: ['data-theme'] });
    return () => observer.disconnect();
  }, []);

  const isDark = theme === 'research-dark';
  const nextTheme: StudioTheme = isDark ? 'research-light' : 'research-dark';

  return (
    <button
      type="button"
      className="sd-studio-btn sd-studio-theme-btn"
      onClick={() => setTheme(nextTheme)}
      aria-label={isDark ? 'Switch to light theme' : 'Switch to dark theme'}
      aria-pressed={isDark}
      title={isDark ? 'Switch to Research Light' : 'Switch to Research Dark'}
    >
      <span className="sd-studio-theme-icon" aria-hidden="true">
        {isDark ? '☀' : '☾'}
      </span>
      <span className="sd-studio-theme-label">{isDark ? 'Light' : 'Dark'}</span>
    </button>
  );
}
