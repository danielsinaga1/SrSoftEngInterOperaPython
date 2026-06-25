import StatusBadge from './StatusBadge';
import type { Figure, FirmConfig } from '../types';

interface Props {
  figuresA: Figure[];
  figuresB: Figure[];
  configA:  FirmConfig;
  configB:  FirmConfig;
}

const CONFIG_DIFFS = [
  {
    key:    'non_ig.include_fallen_angels',
    label:  'Non-IG Fallen Angels',
    firmA:  'false (Excluded)',
    firmB:  'true (Included)',
    impact: 'COR-05 (Marina Bay Resorts, BB-rated) is treated as IG in Firm A but counts toward non-IG aggregate in Firm B (+6%).',
  },
  {
    key:    'gre_concentration.aggregation',
    label:  'GRE Aggregation',
    firmA:  'issuer (per entity)',
    firmB:  'parent (rollup)',
    impact: 'Firm A counts Redhill Power (7%) and Redhill Transport (6%) separately. Firm B rolls them up under Redhill Holdings = 13%.',
  },
  {
    key:    'utilization.format',
    label:  'Utilization Format',
    firmA:  'percent',
    firmB:  'bps_truncated',
    impact: 'Firm B displays utilization in basis points (truncated). 58.3% → 5833 bps. Same math, different convention.',
  },
];

export default function FirmComparison({ figuresA, figuresB, configA, configB }: Props) {
  // Build a lookup so we can find Firm B figures by id
  const figBById = Object.fromEntries(figuresB.map((f) => [f.id, f]));

  // Dynamically detect which figures differ between firms
  const changedCount = figuresA.filter((fA) => {
    const fB = figBById[fA.id];
    return fB && (fA.value !== fB.value || fA.status !== fB.status);
  }).length;

  return (
    <div>
      <div className="mb-6">
        <h2 className="text-xl font-bold text-slate-800">Firm A vs. Firm B</h2>
        <p className="text-sm text-slate-500 mt-0.5">
          Same holdings, same engine &mdash; three house conventions produce different compliance outcomes.
        </p>
      </div>

      <div className="bg-white rounded-xl border border-slate-200 shadow-sm overflow-hidden mb-6">
        <div className="px-5 py-4 bg-slate-50 border-b border-slate-200">
          <h3 className="text-sm font-bold text-slate-700">Configuration Differences</h3>
        </div>
        <div className="divide-y divide-slate-100">
          {CONFIG_DIFFS.map((diff) => (
            <div key={diff.key} className="px-5 py-4 grid grid-cols-1 md:grid-cols-4 gap-3 items-start">
              <div className="md:col-span-1">
                <p className="text-xs font-mono text-slate-500">{diff.key}</p>
                <p className="text-sm font-bold text-slate-800 mt-0.5">{diff.label}</p>
              </div>
              <div className="flex items-center gap-3">
                <div className="flex-1 bg-slate-50 border border-slate-200 rounded-lg px-3 py-2">
                  <p className="text-[10px] text-slate-400 font-bold uppercase mb-0.5">Firm A</p>
                  <p className="text-sm font-semibold text-slate-700">{diff.firmA}</p>
                </div>
                <span className="text-slate-400">→</span>
                <div className="flex-1 bg-amber-50 border border-amber-200 rounded-lg px-3 py-2">
                  <p className="text-[10px] text-amber-600 font-bold uppercase mb-0.5">Firm B</p>
                  <p className="text-sm font-semibold text-amber-800">{diff.firmB}</p>
                </div>
              </div>
              <div className="md:col-span-2 text-xs text-slate-500 leading-relaxed">{diff.impact}</div>
            </div>
          ))}
        </div>
      </div>

      <div className="bg-white rounded-xl border border-slate-200 shadow-sm overflow-hidden">
        <div className="px-5 py-4 bg-slate-50 border-b border-slate-200 flex items-center gap-3">
          <h3 className="text-sm font-bold text-slate-700">Side-by-Side Compliance Results</h3>
          {changedCount > 0 && (
            <span className="text-xs bg-amber-100 text-amber-700 border border-amber-200 rounded px-2 py-0.5 font-medium">
              {changedCount} figure{changedCount !== 1 ? 's' : ''} change
            </span>
          )}
        </div>
        <div className="overflow-x-auto">
          <table className="w-full text-sm">
            <thead>
              <tr className="border-b border-slate-200">
                <th className="text-left px-4 py-3 text-[11px] font-bold text-slate-400 uppercase tracking-wider bg-slate-50">
                  Metric
                </th>
                <th colSpan={3} className="text-center px-4 py-3 text-[11px] font-bold text-slate-500 uppercase tracking-wider bg-slate-50 border-x border-slate-100">
                  Firm A ({configA.utilizationFormat})
                </th>
                <th colSpan={3} className="text-center px-4 py-3 text-[11px] font-bold text-amber-600 uppercase tracking-wider bg-amber-50/50">
                  Firm B ({configB.utilizationFormat})
                </th>
              </tr>
              <tr className="border-b border-slate-200 text-[10px] text-slate-400 font-bold uppercase tracking-wider">
                <th className="text-left px-4 py-2 bg-slate-50" />
                <th className="text-right px-4 py-2 bg-slate-50">Value</th>
                <th className="text-right px-4 py-2 bg-slate-50">Utilization</th>
                <th className="text-right px-4 py-2 bg-slate-50 border-r border-slate-100">Status</th>
                <th className="text-right px-4 py-2 bg-amber-50/30">Value</th>
                <th className="text-right px-4 py-2 bg-amber-50/30">Utilization</th>
                <th className="text-right px-4 py-2 bg-amber-50/30">Status</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {figuresA.map((figA) => {
                const figB    = figBById[figA.id];
                const changed = figB
                  ? figA.value !== figB.value || figA.status !== figB.status
                  : false;
                return (
                  <tr key={figA.id} className={`hover:bg-slate-50/50 transition-colors ${changed ? 'bg-amber-50/20' : ''}`}>
                    <td className="px-4 py-3">
                      <div className="flex items-center gap-2">
                        {changed && <span className="w-1.5 h-1.5 rounded-full bg-amber-400 flex-shrink-0" />}
                        <span className="font-semibold text-slate-800 text-xs">{figA.label}</span>
                      </div>
                      <p className="text-[10px] text-slate-400 mt-0.5 ml-3.5">limit: {figA.limit}</p>
                    </td>
                    <td className="px-4 py-3 text-right font-bold text-slate-700">{figA.value}</td>
                    <td className="px-4 py-3 text-right text-slate-500 text-xs">{figA.utilization}</td>
                    <td className="px-4 py-3 text-right border-r border-slate-100">
                      <StatusBadge status={figA.status} size="sm" />
                    </td>
                    <td className={`px-4 py-3 text-right font-bold ${changed ? 'text-amber-800' : 'text-slate-700'}`}>
                      {figB?.value ?? '—'}
                    </td>
                    <td className={`px-4 py-3 text-right text-xs ${changed ? 'text-amber-600 font-semibold' : 'text-slate-500'}`}>
                      {figB?.utilization ?? '—'}
                    </td>
                    <td className="px-4 py-3 text-right">
                      {figB && <StatusBadge status={figB.status} size="sm" />}
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
        <div className="px-5 py-3 bg-slate-50 border-t border-slate-100 text-xs text-slate-400">
          <span className="inline-flex items-center gap-1.5 mr-4">
            <span className="w-1.5 h-1.5 rounded-full bg-amber-400 inline-block" />
            Changed between firms
          </span>
          Engine is identical for both firms; only{' '}
          <code className="font-mono">firm_A.yaml</code> vs{' '}
          <code className="font-mono">firm_B.yaml</code> differ.
        </div>
      </div>
    </div>
  );
}
