import type { CommandCenterSnapshot, RuntimeMode, StudioRoute } from '../types/studio';

interface HealthBadgeProps {
  commandCenter: CommandCenterSnapshot;
  runtimeMode: RuntimeMode;
  onNavigate: (route: StudioRoute, params?: Record<string, string>) => void;
}

export function HealthBadge({ commandCenter, runtimeMode, onNavigate }: HealthBadgeProps) {
  const summary = commandCenter.payload.summary;
  const merkleShort = (commandCenter.merkle_root || '').slice(0, 10);
  const allOk = summary.all_verified && summary.receipts_verified === summary.receipts_total;

  return (
    <div className="sd-studio-health-group">
      <button
        type="button"
        className={`sd-studio-health-pill ${allOk ? 'is-ok' : 'is-warn'}`}
        onClick={() => onNavigate('atlas')}
        title={`Merkle root ${commandCenter.merkle_root} — Open Evidence Atlas`}
      >
        <span className="sd-studio-health-dot" aria-hidden="true" />
        <span className="sd-studio-health-count">
          {summary.receipts_verified}/{summary.receipts_total} Verified
        </span>
        {merkleShort && (
          <code className="sd-studio-health-hash" aria-label={`Merkle root prefix ${merkleShort}`}>
            {merkleShort}
          </code>
        )}
      </button>
      <button
        type="button"
        className="sd-studio-mode-pill"
        onClick={() => onNavigate('proof')}
        title={
          runtimeMode === 'live_python_backend'
            ? 'Connected to local Python backend (/api/*)'
            : 'Deterministic static browser parity mode (zero 404s)'
        }
      >
        {runtimeMode === 'live_python_backend' ? 'Live API' : 'Static Parity'}
      </button>
    </div>
  );
}
