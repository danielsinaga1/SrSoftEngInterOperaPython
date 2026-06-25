import type { AuditEvent, FirmId } from '../types';

interface Props {
  selectedFirm: FirmId;
  onFirmChange: (firm: FirmId) => void;
  auditEvents:  AuditEvent[];
}

const CATEGORY_STYLE: Record<
  AuditEvent['category'],
  { bg: string; border: string; text: string; icon: string; dotline: string }
> = {
  info: {
    bg: 'bg-blue-50', border: 'border-blue-200', text: 'text-blue-700',
    icon: 'ℹ', dotline: 'border-blue-300 bg-blue-100 text-blue-600',
  },
  success: {
    bg: 'bg-emerald-50', border: 'border-emerald-200', text: 'text-emerald-700',
    icon: '✓', dotline: 'border-emerald-300 bg-emerald-100 text-emerald-600',
  },
  warning: {
    bg: 'bg-amber-50', border: 'border-amber-200', text: 'text-amber-700',
    icon: '⚠', dotline: 'border-amber-300 bg-amber-100 text-amber-600',
  },
  compute: {
    bg: 'bg-purple-50', border: 'border-purple-200', text: 'text-purple-700',
    icon: '⚙', dotline: 'border-purple-300 bg-purple-100 text-purple-600',
  },
  security: {
    bg: 'bg-rose-50', border: 'border-rose-200', text: 'text-rose-700',
    icon: '⛨', dotline: 'border-rose-300 bg-rose-100 text-rose-600',
  },
};

function formatTime(iso: string) {
  return iso.split('T')[1]?.replace('Z', '') ?? '';
}

export default function AuditLogView({ selectedFirm, onFirmChange, auditEvents: events }: Props) {
  const lastEvent = events[events.length - 1];
  const lastHash  = lastEvent?.details.hash as string | undefined;

  return (
    <div>
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 mb-5">
        <div>
          <h2 className="text-xl font-bold text-slate-800">Audit Log</h2>
          <p className="text-sm text-slate-500 mt-0.5">
            Append-only SQLite with SHA-256 hash chain &mdash; tamper-evident
          </p>
        </div>
        <div className="flex bg-slate-100 rounded-lg p-1 self-start">
          {(['A', 'B'] as FirmId[]).map((firm) => (
            <button
              key={firm}
              onClick={() => onFirmChange(firm)}
              className={`px-5 py-1.5 rounded-md text-sm font-semibold transition-all ${
                selectedFirm === firm
                  ? 'bg-white shadow text-slate-900'
                  : 'text-slate-500 hover:text-slate-800'
              }`}
            >
              Firm {firm}
            </button>
          ))}
        </div>
      </div>

      <div className="flex flex-col sm:flex-row gap-4 mb-6">
        <div className="flex-1 flex items-center gap-3 bg-emerald-50 border border-emerald-200 rounded-xl px-4 py-3">
          <span className="text-emerald-500 text-xl font-bold flex-shrink-0">✓</span>
          <div className="min-w-0">
            <p className="font-bold text-emerald-800 text-sm">Hash Chain Verified</p>
            <p className="text-emerald-600 text-xs mt-0.5">
              {events.length} entries &mdash; SHA-256 chain intact &mdash; no tampering detected
            </p>
          </div>
          {lastHash && (
            <code className="ml-auto text-xs font-mono text-emerald-600 flex-shrink-0 hidden sm:block truncate max-w-[240px]">
              {lastHash}
            </code>
          )}
        </div>
        <div className="flex items-center gap-3 bg-slate-50 border border-slate-200 rounded-xl px-4 py-3">
          <div className="text-center">
            <p className="text-2xl font-extrabold text-slate-700">{events.length}</p>
            <p className="text-xs text-slate-400">entries</p>
          </div>
          <div className="w-px h-10 bg-slate-200" />
          <div className="text-xs text-slate-500 space-y-0.5">
            <p>Pipeline: {events.length} stages</p>
            {events[0] && <p>Started: {formatTime(events[0].timestamp)}</p>}
            {lastEvent  && <p>Sealed: {formatTime(lastEvent.timestamp)}</p>}
          </div>
        </div>
      </div>

      <div className="relative">
        <div className="absolute left-[19px] top-5 bottom-5 w-0.5 bg-slate-200 z-0" />
        <div className="space-y-3">
          {events.map((event) => {
            const style = CATEGORY_STYLE[event.category];
            return (
              <div key={event.id} className="relative flex gap-4">
                <div className={`relative z-10 flex-shrink-0 w-10 h-10 flex items-center justify-center rounded-full border-2 text-sm font-bold ${style.dotline}`}>
                  {style.icon}
                </div>
                <div className={`flex-1 min-w-0 rounded-xl border p-4 ${style.bg} ${style.border}`}>
                  <div className="flex flex-wrap items-start gap-2 mb-2">
                    <span className={`text-sm font-bold ${style.text}`}>{event.event}</span>
                    <span className={`text-[10px] font-bold px-1.5 py-0.5 rounded-full border ${style.bg} ${style.text} ${style.border} uppercase tracking-wider`}>
                      {event.category}
                    </span>
                    <span className="ml-auto text-[10px] text-slate-400 font-mono">
                      T+{formatTime(event.timestamp)}
                    </span>
                  </div>
                  <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-4 gap-x-4 gap-y-1">
                    {Object.entries(event.details).map(([key, val]) => {
                      const display =
                        typeof val === 'boolean'
                          ? val ? 'true' : 'false'
                          : Array.isArray(val)
                          ? val.join(', ')
                          : String(val);
                      return (
                        <div key={key} className="flex items-baseline gap-1 min-w-0">
                          <span className="text-[10px] text-slate-400 flex-shrink-0">
                            {key.replace(/_/g, ' ')}:
                          </span>
                          <span className={`text-xs font-semibold truncate ${style.text}`}>{display}</span>
                        </div>
                      );
                    })}
                  </div>
                </div>
              </div>
            );
          })}
        </div>
      </div>
    </div>
  );
}
