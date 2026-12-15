import { useEffect, useState } from 'react';
import type { ReactNode } from 'react';
import type { RuntimeMode, StudioBundle, StudioRoute } from '../types/studio';
import { CommandSearch } from './CommandSearch';
import { HealthBadge } from './HealthBadge';
import { ThemeSwitch } from './ThemeSwitch';

export interface NavItemConfig {
  route: StudioRoute;
  label: string;
  shortLabel: string;
  badge: string;
  description: string;
}

export const STUDIO_NAV_ITEMS: readonly NavItemConfig[] = [
  {
    route: 'atlas',
    label: 'Evidence Atlas',
    shortLabel: 'Atlas',
    badge: '18',
    description: 'North Star cryptographic receipt ledger',
  },
  {
    route: 'course',
    label: 'Course Reader',
    shortLabel: 'Course',
    badge: '10',
    description: 'Sense-to-Silicon chapters, toys & labs',
  },
  {
    route: 'flow',
    label: 'Control Plane & DAGs',
    shortLabel: 'Flow',
    badge: '6+5',
    description: '6-hop pipeline, 10 chaos drills, 5 agent DAGs',
  },
  {
    route: 'labs',
    label: 'Systems Lab Bench',
    shortLabel: 'Labs',
    badge: '11',
    description: 'Roofline, Cluster, Post-Train, RAG, Voice, Memory, FinOps, Data Curation, Edge Quant, Vector ANN, Arena',
  },
  {
    route: 'portfolio',
    label: 'Portfolio Bento',
    shortLabel: 'Bento',
    badge: '50+9',
    description: '50 packages & 9 flagship products',
  },
  {
    route: 'war-room',
    label: 'War-Room & Cert',
    shortLabel: 'War-Room',
    badge: '8+12',
    description: '8 P1 drills & 12-challenge Staff exam',
  },
  {
    route: 'proof',
    label: 'Proof & Career OS',
    shortLabel: 'Proof',
    badge: '16',
    description: 'JD gap engine, briefings, compliance & passport',
  },
];

interface StudioShellProps {
  bundle: StudioBundle;
  runtimeMode: RuntimeMode;
  activeRoute: StudioRoute;
  onNavigate: (route: StudioRoute, params?: Record<string, string>) => void;
  children: ReactNode;
}

export function StudioShell({
  bundle,
  runtimeMode,
  activeRoute,
  onNavigate,
  children,
}: StudioShellProps) {
  const [collapsed, setCollapsed] = useState(false);
  const [mobileOpen, setMobileOpen] = useState(false);

  const ccSummary = bundle.command_center?.payload?.summary;
  const receiptsBadge = String(ccSummary?.receipts_total ?? 22);
  const simulatorsBadge = String(Object.keys(bundle.simulators ?? {}).length || 11);

  const navItems = STUDIO_NAV_ITEMS.map((item) => {
    if (item.route === 'atlas') {
      return { ...item, badge: receiptsBadge };
    }
    if (item.route === 'labs') {
      return { ...item, badge: simulatorsBadge };
    }
    return item;
  });

  useEffect(() => {
    setMobileOpen(false);
  }, [activeRoute]);

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (e.key === 'Escape' && mobileOpen) {
        setMobileOpen(false);
      }
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [mobileOpen]);

  const currentNav =
    navItems.find((item) => item.route === activeRoute) ?? navItems[0];

  return (
    <div className={`sd-studio-shell ${collapsed ? 'is-collapsed' : ''}`}>
      <a href="#studio-main" className="sd-studio-skip">
        Skip to Studio content
      </a>

      {mobileOpen && (
        <div
          className="sd-studio-drawer-backdrop"
          role="presentation"
          onClick={() => setMobileOpen(false)}
        />
      )}

      <aside
        className={`sd-studio-sidebar ${mobileOpen ? 'is-mobile-open' : ''}`}
        aria-label="Studio navigation"
      >
        <div className="sd-studio-brand">
          <button
            type="button"
            className="sd-studio-brand-btn"
            onClick={() => onNavigate('atlas')}
            title="AI Engineering Portfolio — Signal Desk Studio"
          >
            <span className="sd-studio-brand-mark" aria-hidden="true">SD</span>
            {!collapsed && (
              <span className="sd-studio-brand-text">
                <strong>Signal Desk</strong>
                <small>AI Portfolio v0.5</small>
              </span>
            )}
          </button>

          <button
            type="button"
            className="sd-studio-collapse-btn"
            onClick={() => setCollapsed((c) => !c)}
            aria-label={collapsed ? 'Expand sidebar' : 'Collapse sidebar'}
            title={collapsed ? 'Expand sidebar' : 'Collapse sidebar'}
          >
            {collapsed ? '»' : '«'}
          </button>

          <button
            type="button"
            className="sd-studio-mobile-close"
            onClick={() => setMobileOpen(false)}
            aria-label="Close navigation menu"
          >
            ✕
          </button>
        </div>

        <nav className="sd-studio-nav" aria-label="Primary Studio views">
          {navItems.map((item) => {
            const active = item.route === activeRoute;
            return (
              <button
                key={item.route}
                type="button"
                className={`sd-studio-nav-item ${active ? 'is-active' : ''}`}
                aria-current={active ? 'page' : undefined}
                onClick={() => onNavigate(item.route)}
                title={collapsed ? `${item.label} (${item.badge})` : item.description}
              >
                <span className="sd-studio-nav-label">
                  {collapsed ? item.shortLabel : item.label}
                </span>
                {!collapsed && <span className="sd-studio-nav-badge">{item.badge}</span>}
              </button>
            );
          })}
        </nav>

        <div className="sd-studio-sidebar-foot">
          <a href="../index.html" className="sd-studio-classic-link">
            <span aria-hidden="true">←</span>
            {!collapsed && <span>Classic Site</span>}
          </a>
        </div>
      </aside>

      <div className="sd-studio-workspace">
        <header className="sd-studio-topbar">
          <div className="sd-studio-topbar-left">
            <button
              type="button"
              className="sd-studio-btn sd-studio-hamburger"
              onClick={() => setMobileOpen(true)}
              aria-label="Open navigation menu"
              aria-expanded={mobileOpen}
            >
              ☰
            </button>
            <div className="sd-studio-crumb">
              <span className="sd-studio-crumb-kicker">Studio</span>
              <span className="sd-studio-crumb-sep" aria-hidden="true">/</span>
              <span className="sd-studio-crumb-title">{currentNav.label}</span>
            </div>
          </div>

          <div className="sd-studio-topbar-center">
            <CommandSearch bundle={bundle} onNavigate={onNavigate} />
          </div>

          <div className="sd-studio-topbar-right">
            <HealthBadge
              commandCenter={bundle.command_center}
              runtimeMode={runtimeMode}
              onNavigate={onNavigate}
            />
            <ThemeSwitch />
          </div>
        </header>

        <main id="studio-main" className="sd-studio-main" tabIndex={-1}>
          {children}
        </main>
      </div>
    </div>
  );
}
