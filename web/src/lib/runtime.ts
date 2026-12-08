import type { RuntimeMode, StudioBundle, StudioRoute } from '../types/studio';

let cachedRuntimeMode: RuntimeMode | null = null;
let cachedBundle: StudioBundle | null = null;

export const VALID_ROUTES: readonly StudioRoute[] = [
  'atlas',
  'course',
  'flow',
  'labs',
  'portfolio',
  'war-room',
  'proof',
];

/**
 * Probes `../runtime-mode.json` to detect whether the local Python workbench
 * backend is active or whether we are running on static hosting (GitHub Pages).
 * Falls back cleanly to `'static_browser'` with zero unhandled errors.
 */
export async function detectRuntimeMode(): Promise<RuntimeMode> {
  if (cachedRuntimeMode) return cachedRuntimeMode;
  try {
    const resp = await fetch('../runtime-mode.json', { cache: 'no-store' });
    if (resp.ok) {
      const data = (await resp.json()) as { mode?: string };
      if (data.mode === 'live_python_backend') {
        cachedRuntimeMode = 'live_python_backend';
        return cachedRuntimeMode;
      }
    }
  } catch {
    // Expected in static file / offline previews; fall through to static mode.
  }
  cachedRuntimeMode = 'static_browser';
  return cachedRuntimeMode;
}

/**
 * Loads `./data/studio-bundle.json` (single compact fetch, cached in memory).
 */
export async function loadStudioBundle(): Promise<StudioBundle> {
  if (cachedBundle) return cachedBundle;
  const resp = await fetch('./data/studio-bundle.json', { cache: 'no-cache' });
  if (!resp.ok) {
    throw new Error(`Failed to load studio-bundle.json (HTTP ${resp.status})`);
  }
  const data = (await resp.json()) as StudioBundle;
  if (data.schema_version !== 'studio-bundle.v1') {
    throw new Error(`Unexpected studio bundle schema: ${String(data.schema_version)}`);
  }
  cachedBundle = data;
  return data;
}

/**
 * Calls a live `/api/*` endpoint ONLY when `runtimeMode === 'live_python_backend'`.
 * In static hosting mode (or if the live call fails), runs `fallbackFn()`
 * deterministically with zero 404 network requests.
 */
export async function callApiOrFallback<T>(
  path: string,
  options: RequestInit | undefined,
  fallbackFn: () => T | Promise<T>,
  modeOverride?: RuntimeMode,
): Promise<{ data: T; source: 'live' | 'static' }> {
  const mode = modeOverride ?? (await detectRuntimeMode());
  if (mode === 'live_python_backend') {
    try {
      const url = path.startsWith('/') ? path : `/${path}`;
      const resp = await fetch(url, {
        headers: {
          'Content-Type': 'application/json',
          ...(options?.headers ?? {}),
        },
        ...options,
      });
      if (resp.ok) {
        const json = (await resp.json()) as T;
        return { data: json, source: 'live' };
      }
    } catch {
      // Fall back cleanly to deterministic static evaluator
    }
  }
  const fallback = await fallbackFn();
  return { data: fallback, source: 'static' };
}

/**
 * Parses URL hash routing of the form `#/flow?scenario=GD-01` or `#/labs?tab=roofline`.
 */
export function parseHashRoute(hash: string): {
  route: StudioRoute;
  params: Record<string, string>;
} {
  const cleaned = hash.replace(/^#\/?/, '');
  const [rawRoute, queryStr] = cleaned.split('?');
  const candidate = (rawRoute || 'atlas') as StudioRoute;
  const route: StudioRoute = VALID_ROUTES.includes(candidate) ? candidate : 'atlas';
  const params: Record<string, string> = {};
  if (queryStr) {
    const sp = new URLSearchParams(queryStr);
    sp.forEach((v, k) => {
      params[k] = v;
    });
  }
  return { route, params };
}

export function buildHashRoute(
  route: StudioRoute,
  params?: Record<string, string>,
): string {
  const entries = params
    ? Object.entries(params).filter(([, v]) => v !== undefined && v !== '')
    : [];
  if (entries.length === 0) return `#/${route}`;
  const sp = new URLSearchParams();
  for (const [k, v] of entries) {
    sp.set(k, v);
  }
  return `#/${route}?${sp.toString()}`;
}
