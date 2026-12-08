import { useEffect, useMemo, useState } from 'react';
import { Banner, StatStrip, StatusTag } from '@mehtama1234/signal-desk-ui';
import { Sparkline } from '@mehtama1234/signal-desk-ui/charts';
import {
  EaxHero,
  EaxPage,
  EaxSection,
  EaxTag,
  EaxTags,
} from '@mehtama1234/signal-desk-ui/boards/reexports/AtBrief';
import { EaxCard } from '../components/StyledCard';
import { callApiOrFallback } from '../lib/runtime';
import type { FlagshipProduct, StudioPackage, StudioViewProps } from '../types/studio';

interface ProductRunResult {
  product: string;
  scenario: string;
  status: string;
  source: 'live' | 'static';
  elapsed_ms: number;
  summary: string;
  details: Record<string, unknown>;
}

interface PackageBenchResult {
  slug: string;
  passed: boolean;
  elapsed_ms: number;
  headline: string;
  output_snippet: string;
  source: 'live' | 'static';
  command: string;
}

const THEME_OPTIONS = ['ALL', 'T01', 'T02', 'T03', 'T04', 'T05', 'T06', 'T07', 'T08', 'T09', 'T10'] as const;

/**
 * Generates a deterministic 8-point latency/telemetry series for a package's
 * --bench Sparkline, strictly guaranteeing finite numbers and max > min.
 */
function buildBenchSparkline(pkg: StudioPackage): { values: number[]; min: number; max: number } {
  const base = Number.isFinite(pkg.bench.elapsed_ms) && pkg.bench.elapsed_ms > 0 ? pkg.bench.elapsed_ms : 12;
  let hash = 0;
  for (let i = 0; i < pkg.slug.length; i += 1) {
    hash = (hash * 31 + pkg.slug.charCodeAt(i)) >>> 0;
  }
  const values: number[] = [];
  for (let idx = 0; idx < 8; idx += 1) {
    const wave = (((hash >> (idx * 3)) & 7) - 3.5) * 0.06;
    const raw = Math.max(0.5, Number((base * (1 + wave)).toFixed(2)));
    values.push(Number.isFinite(raw) ? raw : base);
  }
  const rawMin = Math.min(...values);
  const rawMax = Math.max(...values);
  const min = Math.max(0, Math.floor(rawMin * 0.85));
  const max = rawMax > min ? Math.ceil(rawMax * 1.15) : min + 10;
  return { values, min, max };
}

export function PortfolioBentoView({ bundle, runtimeMode, routeParams }: StudioViewProps) {
  const products = bundle.products.products;
  const packages = bundle.packages;

  const [searchQuery, setSearchQuery] = useState<string>(routeParams.q ?? '');
  const [selectedTheme, setSelectedTheme] = useState<string>('ALL');
  const [passFilter, setPassFilter] = useState<'all' | 'passed' | 'failed'>('all');

  const [selectedScenarios, setSelectedScenarios] = useState<Record<string, string>>(() => {
    const init: Record<string, string> = {};
    for (const p of products) {
      if (p.scenarios[0]) init[p.name] = p.scenarios[0].id;
    }
    return init;
  });

  const [productRuns, setProductRuns] = useState<Record<string, ProductRunResult>>({});
  const [runningProduct, setRunningProduct] = useState<string | null>(null);

  const [benchRuns, setBenchRuns] = useState<Record<string, PackageBenchResult>>({});
  const [runningPkg, setRunningPkg] = useState<string | null>(null);

  useEffect(() => {
    if (typeof routeParams.q === 'string' && routeParams.q !== searchQuery) {
      setSearchQuery(routeParams.q);
    }
  }, [routeParams.q]);

  const passingCount = useMemo(() => packages.filter((p) => p.bench.passed).length, [packages]);

  const medianElapsedMs = useMemo(() => {
    const times = packages
      .map((p) => p.bench.elapsed_ms)
      .filter((n) => Number.isFinite(n))
      .sort((a, b) => a - b);
    if (times.length === 0) return 0;
    return times[Math.floor(times.length / 2)];
  }, [packages]);

  const filteredPackages = useMemo(() => {
    const q = searchQuery.trim().toLowerCase();
    return packages.filter((pkg) => {
      if (selectedTheme !== 'ALL' && pkg.theme_id !== selectedTheme) return false;
      if (passFilter === 'passed' && !pkg.bench.passed) return false;
      if (passFilter === 'failed' && pkg.bench.passed) return false;
      if (!q) return true;
      return (
        pkg.slug.toLowerCase().includes(q) ||
        pkg.id.toLowerCase().includes(q) ||
        pkg.summary.toLowerCase().includes(q) ||
        pkg.profile.toLowerCase().includes(q) ||
        pkg.theme_id.toLowerCase().includes(q) ||
        pkg.bench.headline.toLowerCase().includes(q)
      );
    });
  }, [packages, searchQuery, selectedTheme, passFilter]);

  async function handleRunProduct(product: FlagshipProduct) {
    const scenarioId = selectedScenarios[product.name] ?? product.scenarios[0]?.id ?? 'default';
    const scenarioObj = product.scenarios.find((s) => s.id === scenarioId) ?? product.scenarios[0];
    setRunningProduct(product.name);
    const t0 = performance.now();
    try {
      const { data, source } = await callApiOrFallback<Record<string, unknown>>(
        `/api/products/${encodeURIComponent(product.name)}/run`,
        {
          method: 'POST',
          body: JSON.stringify({ scenario: scenarioId }),
        },
        () => {
          const wrappedData = packages.filter((p) => product.wrapped_packages.includes(p.slug));
          const allPassed = wrappedData.every((p) => p.bench.passed);
          const totalMs = Number(
            wrappedData.reduce((acc, p) => acc + (Number.isFinite(p.bench.elapsed_ms) ? p.bench.elapsed_ms : 0), 0).toFixed(1),
          );
          return {
            product: product.name,
            scenario: scenarioId,
            status: allPassed ? 'PASS' : 'DEGRADED',
            wrapped_verified: `${wrappedData.filter((p) => p.bench.passed).length}/${product.package_count}`,
            combined_bench_ms: totalMs,
            scenario_title: scenarioObj?.title ?? scenarioId,
            scenario_description: scenarioObj?.description ?? '',
            sample_headline: wrappedData[0]?.bench.headline ?? 'Deterministic preview verified',
          };
        },
        runtimeMode,
      );
      const elapsed = Number((performance.now() - t0).toFixed(1));
      const statusStr = typeof data.status === 'string' ? data.status : 'OK';
      const summaryStr =
        typeof data.summary === 'string'
          ? data.summary
          : typeof data.scenario_description === 'string' && data.scenario_description
            ? data.scenario_description
            : `${product.title} executed scenario "${scenarioObj?.title ?? scenarioId}".`;
      setProductRuns((prev) => ({
        ...prev,
        [product.name]: {
          product: product.name,
          scenario: scenarioObj?.title ?? scenarioId,
          status: statusStr,
          source,
          elapsed_ms: elapsed,
          summary: summaryStr,
          details: data,
        },
      }));
    } finally {
      setRunningProduct(null);
    }
  }

  async function handleRunBench(pkg: StudioPackage) {
    setRunningPkg(pkg.slug);
    try {
      const { data, source } = await callApiOrFallback<Record<string, unknown>>(
        '/api/run-bench',
        {
          method: 'POST',
          body: JSON.stringify({ slug: pkg.slug }),
        },
        () => ({
          slug: pkg.slug,
          passed: pkg.bench.passed,
          elapsed_ms: pkg.bench.elapsed_ms,
          headline: pkg.bench.headline,
          output_snippet: pkg.bench.output_snippet,
          command: pkg.acceptance_cmd,
        }),
        runtimeMode,
      );
      setBenchRuns((prev) => ({
        ...prev,
        [pkg.slug]: {
          slug: pkg.slug,
          passed: Boolean(data.passed ?? pkg.bench.passed),
          elapsed_ms:
            typeof data.elapsed_ms === 'number' && Number.isFinite(data.elapsed_ms)
              ? data.elapsed_ms
              : pkg.bench.elapsed_ms,
          headline: typeof data.headline === 'string' ? data.headline : pkg.bench.headline,
          output_snippet:
            typeof data.output_snippet === 'string'
              ? data.output_snippet
              : typeof data.stdout === 'string'
                ? data.stdout
                : pkg.bench.output_snippet,
          source,
          command: pkg.acceptance_cmd,
        },
      }));
    } finally {
      setRunningPkg(null);
    }
  }

  return (
    <EaxPage className="sd-studio-atlas-page">
      <EaxHero
        kicker="PORTFOLIO BENTO GALLERY · 9 PRODUCTS · 50 PACKAGES"
        title={['Executable products and', 'benchmarked Python modules.']}
        sub={`Every package ships with a deterministic --bench harness and wraps cleanly into 9 domain products. Runtime: ${runtimeMode === 'live_python_backend' ? 'Live Python backend (/api/products/* & /api/run-bench)' : 'Static browser deterministic receipt preview'}.`}
      />

      <div className="sd-studio-stat-wrap">
        <StatStrip
          label="Portfolio benchmark summary"
          items={[
            {
              label: 'Flagship Products',
              value: String(bundle.products.product_count),
              tag: <StatusTag kind="public">27 scenarios</StatusTag>,
            },
            {
              label: 'Packages Passing',
              value: `${passingCount}/${packages.length}`,
              tag: <StatusTag kind="public">--bench verified</StatusTag>,
            },
            {
              label: 'Wrapped Coverage',
              value: `${bundle.products.total_wrapped_packages}/${packages.length}`,
              tag: <StatusTag kind="reading">10 themes (T01–T10)</StatusTag>,
            },
            {
              label: 'Median Bench Time',
              value: `${medianElapsedMs} ms`,
              tag: <StatusTag kind="reading">Zero-GPU stdlib</StatusTag>,
            },
          ]}
        />
      </div>

      {/* Section 1: 9 Flagship Products Bento Grid */}
      <EaxSection
        icon="layers"
        title="9 Flagship Products Bento Grid"
        tone="rust"
        tags={
          <EaxTags>
            <EaxTag tone="rust">{products.length} Products</EaxTag>
            <EaxTag tone="muted">3 Executable Scenarios Each</EaxTag>
          </EaxTags>
        }
      >
        <div
          style={{
            display: 'grid',
            gridTemplateColumns: 'repeat(auto-fill, minmax(min(100%, 320px), 1fr))',
            gap: '0.9rem',
          }}
        >
          {products.map((product) => {
            const activeScenarioId = selectedScenarios[product.name] ?? product.scenarios[0]?.id ?? '';
            const runResult = productRuns[product.name];
            const isRunning = runningProduct === product.name;

            return (
              <EaxCard
                key={product.name}
                edge="rust"
                style={{
                  padding: '1rem',
                  display: 'flex',
                  flexDirection: 'column',
                  gap: '0.6rem',
                  minWidth: 0,
                }}
              >
                <div
                  style={{
                    display: 'flex',
                    justifyContent: 'space-between',
                    alignItems: 'center',
                    gap: '0.5rem',
                    flexWrap: 'wrap',
                  }}
                >
                  <span
                    style={{
                      fontFamily: 'var(--font-mono, monospace)',
                      fontSize: '0.72rem',
                      textTransform: 'uppercase',
                      color: 'var(--rust, #9a4a22)',
                      fontWeight: 600,
                    }}
                  >
                    {product.domain}
                  </span>
                  <span
                    style={{
                      fontFamily: 'var(--font-mono, monospace)',
                      fontSize: '0.72rem',
                      padding: '0.12rem 0.45rem',
                      borderRadius: '999px',
                      background: 'var(--sand, #ece4d5)',
                      color: 'var(--ink, #2b2622)',
                    }}
                  >
                    {product.package_count} pkgs
                  </span>
                </div>

                <div>
                  <h4
                    style={{
                      margin: 0,
                      fontFamily: 'var(--font-display, Georgia, serif)',
                      fontSize: '1.12rem',
                      color: 'var(--ink, #2b2622)',
                    }}
                  >
                    {product.title}
                  </h4>
                  <p
                    style={{
                      margin: '0.25rem 0 0',
                      fontSize: '0.86rem',
                      lineHeight: 1.45,
                      color: 'var(--muted, #5a5047)',
                    }}
                  >
                    {product.subtitle}
                  </p>
                </div>

                {/* Wrapped package pills */}
                <div style={{ display: 'flex', flexWrap: 'wrap', gap: '0.3rem' }}>
                  {product.wrapped_packages.map((slug) => (
                    <button
                      key={slug}
                      type="button"
                      onClick={() => {
                        setSearchQuery(slug);
                        setSelectedTheme('ALL');
                      }}
                      title={`Filter packages by ${slug}`}
                      style={{
                        fontFamily: 'var(--font-mono, monospace)',
                        fontSize: '0.7rem',
                        padding: '0.12rem 0.42rem',
                        borderRadius: '4px',
                        border: '1px solid color-mix(in srgb, var(--ink, #2b2622) 18%, transparent)',
                        background: 'var(--page, #f3ede2)',
                        color: 'var(--ink, #2b2622)',
                        cursor: 'pointer',
                      }}
                    >
                      {slug}
                    </button>
                  ))}
                </div>

                {/* 3 Executable Scenarios */}
                <div
                  style={{
                    display: 'flex',
                    flexDirection: 'column',
                    gap: '0.3rem',
                    paddingTop: '0.35rem',
                    borderTop: '1px solid color-mix(in srgb, var(--ink, #2b2622) 10%, transparent)',
                  }}
                >
                  <span
                    style={{
                      fontFamily: 'var(--font-mono, monospace)',
                      fontSize: '0.68rem',
                      textTransform: 'uppercase',
                      color: 'var(--muted, #5a5047)',
                    }}
                  >
                    Executable Scenarios ({product.scenarios.length})
                  </span>
                  {product.scenarios.map((sc) => {
                    const isPicked = activeScenarioId === sc.id;
                    return (
                      <button
                        key={sc.id}
                        type="button"
                        onClick={() =>
                          setSelectedScenarios((prev) => ({ ...prev, [product.name]: sc.id }))
                        }
                        aria-pressed={isPicked}
                        style={{
                          textAlign: 'left',
                          padding: '0.38rem 0.55rem',
                          borderRadius: '6px',
                          border: `1px solid ${
                            isPicked
                              ? 'var(--rust, #9a4a22)'
                              : 'color-mix(in srgb, var(--ink, #2b2622) 14%, transparent)'
                          }`,
                          background: isPicked ? 'var(--sand, #ece4d5)' : 'transparent',
                          color: 'var(--ink, #2b2622)',
                          cursor: 'pointer',
                          fontSize: '0.8rem',
                          lineHeight: 1.3,
                        }}
                      >
                        <strong style={{ display: 'block', fontSize: '0.8rem' }}>{sc.title}</strong>
                        <span style={{ color: 'var(--muted, #5a5047)', fontSize: '0.75rem' }}>
                          {sc.description}
                        </span>
                      </button>
                    );
                  })}
                </div>

                <div style={{ marginTop: 'auto', paddingTop: '0.35rem' }}>
                  <button
                    type="button"
                    className="sd-studio-primary-btn"
                    disabled={isRunning}
                    onClick={() => void handleRunProduct(product)}
                    style={{ width: '100%' }}
                  >
                    {isRunning ? 'Running Product Sandbox…' : 'Run Product Sandbox'}
                  </button>
                </div>

                {runResult && (
                  <div
                    style={{
                      padding: '0.6rem',
                      borderRadius: '6px',
                      background: 'var(--page, #f3ede2)',
                      border: '1px solid color-mix(in srgb, var(--ink, #2b2622) 16%, transparent)',
                      fontSize: '0.78rem',
                      fontFamily: 'var(--font-mono, monospace)',
                      overflowWrap: 'anywhere',
                    }}
                  >
                    <div
                      style={{
                        display: 'flex',
                        justifyContent: 'space-between',
                        gap: '0.4rem',
                        marginBottom: '0.25rem',
                      }}
                    >
                      <strong style={{ color: 'var(--rust, #9a4a22)' }}>
                        {runResult.status} · {runResult.source.toUpperCase()}
                      </strong>
                      <span style={{ color: 'var(--muted, #5a5047)' }}>{runResult.elapsed_ms} ms</span>
                    </div>
                    <div style={{ color: 'var(--ink, #2b2622)', marginBottom: '0.25rem' }}>
                      {runResult.summary}
                    </div>
                    <pre
                      style={{
                        margin: 0,
                        padding: '0.4rem',
                        borderRadius: '4px',
                        background: 'var(--sand, #ece4d5)',
                        color: 'var(--ink, #2b2622)',
                        fontSize: '0.7rem',
                        overflowX: 'auto',
                        maxHeight: '120px',
                      }}
                    >
                      {JSON.stringify(runResult.details, null, 2)}
                    </pre>
                  </div>
                )}
              </EaxCard>
            );
          })}
        </div>
      </EaxSection>

      {/* Section 2: Filterable 50-Package Bento Gallery */}
      <EaxSection
        icon="layers"
        title="Filterable 50-Package Bento Gallery"
        tone="dark"
        tags={
          <EaxTags>
            <EaxTag tone="ink" filled>
              {filteredPackages.length}/{packages.length} Shown
            </EaxTag>
            <EaxTag tone="muted">Sparkline --bench Telemetry</EaxTag>
          </EaxTags>
        }
      >
        {/* Filter Controls */}
        <div
          style={{
            display: 'flex',
            flexDirection: 'column',
            gap: '0.65rem',
            marginBottom: '1rem',
            padding: '0.85rem',
            borderRadius: '8px',
            background: 'var(--paper, #fbf7f0)',
            border: '1px solid color-mix(in srgb, var(--ink, #2b2622) 16%, transparent)',
          }}
        >
          <div
            style={{
              display: 'flex',
              flexWrap: 'wrap',
              gap: '0.6rem',
              alignItems: 'center',
            }}
          >
            <label style={{ flex: '1 1 240px', minWidth: 0 }}>
              <span className="sd-studio-skip">Search packages</span>
              <input
                type="search"
                value={searchQuery}
                onChange={(e) => setSearchQuery(e.target.value)}
                placeholder="Search 50 packages by slug, profile, theme, or metric…"
                aria-label="Search packages"
                style={{
                  width: '100%',
                  padding: '0.5rem 0.75rem',
                  borderRadius: '6px',
                  border: '1px solid color-mix(in srgb, var(--ink, #2b2622) 24%, transparent)',
                  background: 'var(--page, #f3ede2)',
                  color: 'var(--ink, #2b2622)',
                  fontSize: '0.88rem',
                }}
              />
            </label>

            <div style={{ display: 'flex', gap: '0.35rem', flexWrap: 'wrap' }}>
              {(['all', 'passed', 'failed'] as const).map((status) => (
                <button
                  key={status}
                  type="button"
                  className={`sd-studio-layer-tab ${passFilter === status ? 'is-active' : ''}`}
                  onClick={() => setPassFilter(status)}
                >
                  {status === 'all' ? 'All Status' : status === 'passed' ? 'PASS Only' : 'FAIL Only'}
                </button>
              ))}
              {(searchQuery || selectedTheme !== 'ALL' || passFilter !== 'all') && (
                <button
                  type="button"
                  className="sd-studio-btn"
                  onClick={() => {
                    setSearchQuery('');
                    setSelectedTheme('ALL');
                    setPassFilter('all');
                  }}
                >
                  Reset Filters
                </button>
              )}
            </div>
          </div>

          <div
            className="sd-studio-layer-bar"
            role="tablist"
            aria-label="Filter packages by chapter theme"
            style={{ marginBottom: 0 }}
          >
            {THEME_OPTIONS.map((theme) => (
              <button
                key={theme}
                type="button"
                role="tab"
                aria-selected={selectedTheme === theme}
                className={`sd-studio-layer-tab ${selectedTheme === theme ? 'is-active' : ''}`}
                onClick={() => setSelectedTheme(theme)}
              >
                {theme === 'ALL' ? 'All Themes' : theme}
              </button>
            ))}
          </div>
        </div>

        {filteredPackages.length === 0 ? (
          <Banner kind="info" title="No packages match the current filter">
            Try clearing your search query or switching back to All Themes.
          </Banner>
        ) : (
          <div
            style={{
              display: 'grid',
              gridTemplateColumns: 'repeat(auto-fill, minmax(min(100%, 300px), 1fr))',
              gap: '0.8rem',
            }}
          >
            {filteredPackages.map((pkg) => {
              const spark = buildBenchSparkline(pkg);
              const benchResult = benchRuns[pkg.slug];
              const isRunning = runningPkg === pkg.slug;

              return (
                <EaxCard
                  key={pkg.id}
                  edge="dark"
                  style={{
                    padding: '0.9rem',
                    display: 'flex',
                    flexDirection: 'column',
                    gap: '0.45rem',
                    minWidth: 0,
                  }}
                >
                  <div
                    style={{
                      display: 'flex',
                      justifyContent: 'space-between',
                      alignItems: 'center',
                      gap: '0.4rem',
                      fontFamily: 'var(--font-mono, monospace)',
                      fontSize: '0.72rem',
                    }}
                  >
                    <span style={{ color: 'var(--muted, #5a5047)' }}>
                      {pkg.id} · {pkg.theme_id} · Ch{pkg.chapter}
                    </span>
                    <span
                      className={`sd-studio-receipt-status ${pkg.bench.passed ? 'is-ok' : 'is-err'}`}
                    >
                      {pkg.bench.passed ? 'PASS' : 'FAIL'}
                    </span>
                  </div>

                  <div
                    style={{
                      fontFamily: 'var(--font-display, Georgia, serif)',
                      fontWeight: 600,
                      fontSize: '1rem',
                      color: 'var(--ink, #2b2622)',
                      overflowWrap: 'anywhere',
                    }}
                  >
                    {pkg.slug}
                  </div>

                  <p
                    style={{
                      margin: 0,
                      fontSize: '0.82rem',
                      lineHeight: 1.4,
                      color: 'var(--muted, #5a5047)',
                    }}
                  >
                    {pkg.summary}
                  </p>

                  {/* Sparkline & Elapsed Metric */}
                  <div
                    style={{
                      display: 'flex',
                      alignItems: 'center',
                      justifyContent: 'space-between',
                      gap: '0.6rem',
                      padding: '0.45rem 0.55rem',
                      borderRadius: '6px',
                      background: 'var(--page, #f3ede2)',
                      border: '1px solid color-mix(in srgb, var(--ink, #2b2622) 10%, transparent)',
                    }}
                  >
                    <div style={{ minWidth: 0, flex: 1 }}>
                      <div
                        style={{
                          fontFamily: 'var(--font-mono, monospace)',
                          fontSize: '0.74rem',
                          fontWeight: 600,
                          color: 'var(--ink, #2b2622)',
                        }}
                      >
                        {pkg.bench.elapsed_ms} ms
                      </div>
                      <div
                        style={{
                          fontSize: '0.72rem',
                          color: 'var(--muted, #5a5047)',
                          overflow: 'hidden',
                          textOverflow: 'ellipsis',
                          whiteSpace: 'nowrap',
                        }}
                        title={pkg.bench.headline}
                      >
                        {pkg.bench.headline}
                      </div>
                    </div>
                    <div style={{ flexShrink: 0 }}>
                      <Sparkline
                        values={spark.values}
                        min={spark.min}
                        max={spark.max}
                        width={88}
                        height={26}
                        area
                        label={`${pkg.slug} benchmark latency profile`}
                      />
                    </div>
                  </div>

                  <div
                    style={{
                      marginTop: 'auto',
                      display: 'flex',
                      justifyContent: 'space-between',
                      alignItems: 'center',
                      gap: '0.4rem',
                      paddingTop: '0.35rem',
                    }}
                  >
                    <span
                      style={{
                        fontFamily: 'var(--font-mono, monospace)',
                        fontSize: '0.68rem',
                        color: 'var(--muted, #5a5047)',
                        overflow: 'hidden',
                        textOverflow: 'ellipsis',
                        whiteSpace: 'nowrap',
                      }}
                      title={pkg.profile}
                    >
                      {pkg.profile}
                    </span>
                    <button
                      type="button"
                      className="sd-studio-btn"
                      disabled={isRunning}
                      onClick={() => void handleRunBench(pkg)}
                      style={{ flexShrink: 0 }}
                    >
                      {isRunning ? 'Running…' : 'Run --bench'}
                    </button>
                  </div>

                  {benchResult && (
                    <div
                      style={{
                        marginTop: '0.25rem',
                        padding: '0.5rem',
                        borderRadius: '6px',
                        background: 'var(--sand, #ece4d5)',
                        fontFamily: 'var(--font-mono, monospace)',
                        fontSize: '0.7rem',
                        color: 'var(--ink, #2b2622)',
                        overflowWrap: 'anywhere',
                      }}
                    >
                      <div style={{ display: 'flex', justifyContent: 'space-between', marginBottom: '0.2rem' }}>
                        <strong>
                          {benchResult.passed ? 'PASS' : 'FAIL'} · {benchResult.source.toUpperCase()}
                        </strong>
                        <span>{benchResult.elapsed_ms} ms</span>
                      </div>
                      <div style={{ color: 'var(--muted, #5a5047)', marginBottom: '0.2rem' }}>
                        $ {benchResult.command}
                      </div>
                      <div>{benchResult.output_snippet || benchResult.headline}</div>
                    </div>
                  )}
                </EaxCard>
              );
            })}
          </div>
        )}
      </EaxSection>
    </EaxPage>
  );
}
