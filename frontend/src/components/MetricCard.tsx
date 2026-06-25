import StatusBadge from './StatusBadge';
import type { Figure } from '../types';

interface Props {
  figure: Figure;
  isSelected: boolean;
  onClick: () => void;
}

const CATEGORY_LABEL: Record<string, string> = {
  allocation: 'Allocation',
  concentration: 'Concentration',
  risk: 'Risk',
};

const CATEGORY_DOT: Record<string, string> = {
  allocation: 'bg-blue-400',
  concentration: 'bg-purple-400',
  risk: 'bg-teal-400',
};

const BAR_COLOR: Record<string, string> = {
  OK: 'bg-emerald-400',
  BREACH: 'bg-red-500',
  'AT LIMIT': 'bg-amber-400',
  ERROR: 'bg-red-500',
};

export default function MetricCard({ figure, isSelected, onClick }: Props) {
  const barWidth = Math.min(figure.utilizationPct, 100);

  const borderClass = isSelected
    ? 'border-indigo-400 ring-2 ring-indigo-100'
    : figure.status === 'BREACH'
    ? 'border-red-200 bg-red-50/40 hover:border-red-300'
    : figure.status === 'AT LIMIT'
    ? 'border-amber-200 bg-amber-50/40 hover:border-amber-300'
    : 'border-slate-200 hover:border-slate-300 hover:shadow-md';

  return (
    <button
      onClick={onClick}
      className={`w-full text-left rounded-xl border p-4 bg-white shadow-sm transition-all duration-150 ${borderClass}`}
    >
      <div className="flex items-center justify-between mb-3">
        <div className="flex items-center gap-1.5">
          <span className={`w-2 h-2 rounded-full flex-shrink-0 ${CATEGORY_DOT[figure.category]}`} />
          <span className="text-[10px] font-bold text-slate-400 uppercase tracking-widest">
            {CATEGORY_LABEL[figure.category]}
          </span>
        </div>
        <StatusBadge status={figure.status} size="sm" />
      </div>

      <h3 className="text-sm font-bold text-slate-800 mb-3 leading-snug">{figure.label}</h3>

      <div className="flex items-baseline justify-between gap-2 mb-2">
        <span className="text-xl font-extrabold text-slate-900 tracking-tight">{figure.value}</span>
        <span className="text-[11px] text-slate-400 font-medium">{figure.limit}</span>
      </div>

      <div className="space-y-1">
        <div className="h-1.5 bg-slate-100 rounded-full overflow-hidden">
          <div
            className={`h-full rounded-full transition-all ${BAR_COLOR[figure.status]}`}
            style={{ width: `${barWidth}%` }}
          />
        </div>
        <div className="flex justify-between items-center">
          <span className="text-[10px] text-slate-400">utilization</span>
          <span
            className={`text-[10px] font-semibold ${
              figure.status === 'BREACH'
                ? 'text-red-600'
                : figure.status === 'AT LIMIT'
                ? 'text-amber-600'
                : 'text-slate-500'
            }`}
          >
            {figure.utilization}
          </span>
        </div>
      </div>

      <p className="text-[10px] text-indigo-400 font-medium mt-3 flex items-center gap-1">
        <span>View traceability</span>
        <span>→</span>
      </p>
    </button>
  );
}
