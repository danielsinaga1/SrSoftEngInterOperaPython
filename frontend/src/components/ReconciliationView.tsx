import StatusBadge from './StatusBadge';
import type { FirmId, ReconciliationOutput, Status } from '../types';

interface Props {
  selectedFirm:   FirmId;
  onFirmChange:   (firm: FirmId) => void;
  reconciliation: ReconciliationOutput;
}

const PassIcon = ({ pass }: { pass: boolean }) => (
  <span
    className={`inline-flex items-center justify-center w-5 h-5 rounded-full text-xs font-bold ${
      pass ? 'bg-emerald-100 text-emerald-700' : 'bg-red-100 text-red-700'
    }`}
  >
    {pass ? '✓' : '✗'}
  </span>
);

export default function ReconciliationView({ selectedFirm, onFirmChange, reconciliation: recon }: Props) {
  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h2 className="text-xl font-bold text-slate-800">Reconciliation Report</h2>
          <p className="text-sm text-slate-500 mt-0.5">
            Computed figures vs. answer key &mdash; traceability &mdash; narrative firewall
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

      <div className="grid grid-cols-3 gap-4">
        {[
          {
            label:  'Reconciliation',
            pass:   recon.allPass,
            detail: `${recon.rows.filter((r) => r.pass).length} / ${recon.rows.length} rows pass`,
          },
          {
            label:  'Traceability',
            pass:   recon.traceability.allPass,
            detail: `${recon.traceability.rows.filter((r) => r.pass).length} / ${recon.traceability.rows.length} figures traced`,
          },
          {
            label:  'Narrative Firewall',
            pass:   recon.firewall.pass,
            detail: `${recon.firewall.allowedCount} numbers allowed · ${recon.firewall.violations.length} violations`,
          },
        ].map((item) => (
          <div
            key={item.label}
            className={`rounded-xl border p-4 ${
              item.pass ? 'bg-emerald-50 border-emerald-200' : 'bg-red-50 border-red-200'
            }`}
          >
            <div className="flex items-center gap-2 mb-1">
              <span className={`text-xl font-bold ${item.pass ? 'text-emerald-500' : 'text-red-500'}`}>
                {item.pass ? '✓' : '✗'}
              </span>
              <span className={`font-bold text-sm ${item.pass ? 'text-emerald-800' : 'text-red-800'}`}>
                {item.label}
              </span>
            </div>
            <p className={`text-xs ${item.pass ? 'text-emerald-600' : 'text-red-600'}`}>{item.detail}</p>
          </div>
        ))}
      </div>

      <div className="bg-white rounded-xl border border-slate-200 shadow-sm overflow-hidden">
        <div className="px-5 py-4 bg-slate-50 border-b border-slate-200">
          <h3 className="text-sm font-bold text-slate-700">Reconciliation — Computed vs. Expected</h3>
          <p className="text-xs text-slate-500 mt-0.5">
            Verifies the engine produces the correct result per each firm's configuration.
          </p>
        </div>
        <div className="overflow-x-auto">
          <table className="w-full text-sm">
            <thead>
              <tr className="border-b border-slate-200 text-[11px] font-bold text-slate-400 uppercase tracking-wider">
                <th className="text-left px-4 py-3 bg-slate-50">Metric</th>
                <th className="text-right px-4 py-3 bg-slate-50">Computed</th>
                <th className="text-right px-4 py-3 bg-slate-50">Expected</th>
                <th className="text-right px-4 py-3 bg-slate-50">Delta</th>
                <th className="text-center px-4 py-3 bg-slate-50">Computed Status</th>
                <th className="text-center px-4 py-3 bg-slate-50">Expected Status</th>
                <th className="text-center px-4 py-3 bg-slate-50">Pass</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {recon.rows.map((row) => (
                <tr key={row.figure} className="hover:bg-slate-50/50 transition-colors">
                  <td className="px-4 py-3">
                    <p className="font-semibold text-slate-800 text-xs">{row.metric}</p>
                    <p className="text-[10px] text-slate-400 font-mono mt-0.5">{row.figure}</p>
                  </td>
                  <td className="px-4 py-3 text-right font-bold text-slate-700">{row.computedValue}</td>
                  <td className="px-4 py-3 text-right text-slate-600">{row.expectedValue}</td>
                  <td className="px-4 py-3 text-right">
                    <span className={`font-mono text-xs font-semibold ${
                      /^\+0(\.0+)?$/.test(row.delta) ? 'text-emerald-600' : 'text-red-600'
                    }`}>
                      {row.delta}
                    </span>
                  </td>
                  <td className="px-4 py-3 text-center">
                    <StatusBadge status={row.computedStatus as Status} size="sm" />
                  </td>
                  <td className="px-4 py-3 text-center">
                    <StatusBadge status={row.expectedStatus as Status} size="sm" />
                  </td>
                  <td className="px-4 py-3 text-center">
                    <PassIcon pass={row.pass} />
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      <div className="bg-white rounded-xl border border-slate-200 shadow-sm overflow-hidden">
        <div className="px-5 py-4 bg-slate-50 border-b border-slate-200">
          <h3 className="text-sm font-bold text-slate-700">Traceability Check</h3>
          <p className="text-xs text-slate-500 mt-0.5">
            Every figure must have a graph path and a source citation.
          </p>
        </div>
        <div className="overflow-x-auto">
          <table className="w-full text-sm">
            <thead>
              <tr className="border-b border-slate-200 text-[11px] font-bold text-slate-400 uppercase tracking-wider">
                <th className="text-left px-4 py-3 bg-slate-50">Figure</th>
                <th className="text-center px-4 py-3 bg-slate-50">Graph Path</th>
                <th className="text-center px-4 py-3 bg-slate-50">Citation</th>
                <th className="text-left px-4 py-3 bg-slate-50">Source Reference</th>
                <th className="text-center px-4 py-3 bg-slate-50">Pass</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {recon.traceability.rows.map((row) => (
                <tr key={row.figure} className="hover:bg-slate-50/50 transition-colors">
                  <td className="px-4 py-3 font-mono text-xs font-semibold text-slate-600">{row.figure}</td>
                  <td className="px-4 py-3 text-center"><PassIcon pass={row.hasGraphPath} /></td>
                  <td className="px-4 py-3 text-center"><PassIcon pass={row.hasCitation} /></td>
                  <td className="px-4 py-3 font-mono text-xs text-indigo-600 break-all">{row.source}</td>
                  <td className="px-4 py-3 text-center"><PassIcon pass={row.pass} /></td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      <div className={`rounded-xl border p-5 ${recon.firewall.pass ? 'bg-emerald-50 border-emerald-200' : 'bg-red-50 border-red-200'}`}>
        <div className="flex items-center gap-3 mb-3">
          <span className={`text-2xl ${recon.firewall.pass ? 'text-emerald-500' : 'text-red-500'}`}>
            {recon.firewall.pass ? '✓' : '✗'}
          </span>
          <div>
            <h3 className="font-bold text-slate-800">Narrative Firewall</h3>
            <p className="text-xs text-slate-500 mt-0.5">
              Ensures no number appears in the narrative that was not produced by the deterministic compute stage.
            </p>
          </div>
        </div>
        <div className="grid grid-cols-3 gap-4 text-sm">
          <div>
            <p className="text-[10px] text-slate-400 font-bold uppercase mb-0.5">Status</p>
            <p className={`font-bold ${recon.firewall.pass ? 'text-emerald-700' : 'text-red-700'}`}>
              {recon.firewall.pass ? 'PASSED' : 'FAILED'}
            </p>
          </div>
          <div>
            <p className="text-[10px] text-slate-400 font-bold uppercase mb-0.5">Allowed Numbers</p>
            <p className="font-bold text-slate-700">{recon.firewall.allowedCount}</p>
          </div>
          <div>
            <p className="text-[10px] text-slate-400 font-bold uppercase mb-0.5">Violations</p>
            <p className={`font-bold ${recon.firewall.violations.length > 0 ? 'text-red-600' : 'text-emerald-600'}`}>
              {recon.firewall.violations.length === 0 ? 'None' : recon.firewall.violations.join(', ')}
            </p>
          </div>
        </div>
      </div>
    </div>
  );
}
