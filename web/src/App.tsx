import { Suspense, lazy, useCallback, useEffect, useState } from 'react';
import {
  buildHashRoute,
  detectRuntimeMode,
  loadStudioBundle,
  parseHashRoute,
} from './lib/runtime';
import { StudioShell } from './shell/StudioShell';
import type { RuntimeMode, StudioBundle, StudioRoute, StudioViewProps } from './types/studio';
import { AtlasHomeView } from './views/AtlasHomeView';

const CourseReaderView = lazy(() =>
  import('./views/CourseReaderView').then((m) => ({ default: m.CourseReaderView })),
);
const FlowControlPlaneView = lazy(() =>
  import('./views/FlowControlPlaneView').then((m) => ({ default: m.FlowControlPlaneView })),
);
const SystemsLabBenchView = lazy(() =>
  import('./views/SystemsLabBenchView').then((m) => ({ default: m.SystemsLabBenchView })),
);
const PortfolioBentoView = lazy(() =>
  import('./views/PortfolioBentoView').then((m) => ({ default: m.PortfolioBentoView })),
);
const WarRoomCertView = lazy(() =>
  import('./views/WarRoomCertView').then((m) => ({ default: m.WarRoomCertView })),
);
const ProofCareerView = lazy(() =>
  import('./views/ProofCareerView').then((m) => ({ default: m.ProofCareerView })),
);

function ViewLoadingFallback() {
  return (
    <div className="sd-studio-state-screen" aria-busy="true">
      <p className="sd-studio-loading-kicker">SIGNAL DESK V0.4.0</p>
      <h2>Loading workspace module…</h2>
    </div>
  );
}

export function App() {
  const [bundle, setBundle] = useState<StudioBundle | null>(null);
  const [runtimeMode, setRuntimeMode] = useState<RuntimeMode>('static_browser');
  const [error, setError] = useState<string | null>(null);

  const initial = parseHashRoute(window.location.hash);
  const [route, setRoute] = useState<StudioRoute>(initial.route);
  const [routeParams, setRouteParams] = useState<Record<string, string>>(initial.params);

  useEffect(() => {
    let active = true;
    Promise.all([loadStudioBundle(), detectRuntimeMode()])
      .then(([loadedBundle, mode]) => {
        if (!active) return;
        setBundle(loadedBundle);
        setRuntimeMode(mode);
      })
      .catch((err: unknown) => {
        if (!active) return;
        setError(err instanceof Error ? err.message : 'Unable to load Studio data bundle.');
      });
    return () => {
      active = false;
    };
  }, []);

  useEffect(() => {
    const onHashChange = () => {
      const parsed = parseHashRoute(window.location.hash);
      setRoute(parsed.route);
      setRouteParams(parsed.params);
    };
    window.addEventListener('hashchange', onHashChange);
    return () => window.removeEventListener('hashchange', onHashChange);
  }, []);

  const handleNavigate = useCallback(
    (nextRoute: StudioRoute, params?: Record<string, string>) => {
      const nextHash = buildHashRoute(nextRoute, params);
      if (window.location.hash !== nextHash) {
        window.location.hash = nextHash;
      }
      setRoute(nextRoute);
      setRouteParams(params ?? {});
      const mainEl = document.getElementById('studio-main');
      if (mainEl) mainEl.scrollTo?.({ top: 0 });
    },
    [],
  );

  if (error) {
    return (
      <div className="sd-studio-state-screen" role="alert">
        <h1>Signal Desk Studio failed to initialize</h1>
        <p>{error}</p>
        <p>
          Run <code>python3 scripts/export_studio_data.py</code> to generate{' '}
          <code>site/studio/data/studio-bundle.json</code>.
        </p>
        <a href="../index.html" className="sd-studio-secondary-link">
          ← Return to Classic Site
        </a>
      </div>
    );
  }

  if (!bundle) {
    return (
      <div className="sd-studio-state-screen" aria-busy="true">
        <p className="sd-studio-loading-kicker">SIGNAL DESK V0.4.0</p>
        <h1>Loading verified portfolio evidence bundle…</h1>
      </div>
    );
  }

  const viewProps: StudioViewProps = {
    bundle,
    runtimeMode,
    onNavigate: handleNavigate,
    routeParams,
  };

  let activeView: JSX.Element;
  switch (route) {
    case 'course':
      activeView = <CourseReaderView {...viewProps} />;
      break;
    case 'flow':
      activeView = <FlowControlPlaneView {...viewProps} />;
      break;
    case 'labs':
      activeView = <SystemsLabBenchView {...viewProps} />;
      break;
    case 'portfolio':
      activeView = <PortfolioBentoView {...viewProps} />;
      break;
    case 'war-room':
      activeView = <WarRoomCertView {...viewProps} />;
      break;
    case 'proof':
      activeView = <ProofCareerView {...viewProps} />;
      break;
    case 'atlas':
    default:
      activeView = <AtlasHomeView {...viewProps} />;
      break;
  }

  return (
    <StudioShell
      bundle={bundle}
      runtimeMode={runtimeMode}
      activeRoute={route}
      onNavigate={handleNavigate}
    >
      <Suspense fallback={<ViewLoadingFallback />}>{activeView}</Suspense>
    </StudioShell>
  );
}

export default App;
