import type { Holding } from '../types';

interface Props {
  holdings: Holding[];
}

const RATING_COLOR = (rating: string) => {
  if (['AAA', 'AA+', 'AA', 'AA-'].includes(rating)) return 'text-emerald-700 font-bold';
  if (['A+', 'A', 'A-'].includes(rating))            return 'text-emerald-600 font-semibold';
  if (['BBB+', 'BBB', 'BBB-'].includes(rating))      return 'text-slate-700 font-semibold';
  if (['BB+', 'BB', 'BB-'].includes(rating))         return 'text-amber-700 font-semibold';
  return 'text-red-700 font-semibold';
};

const TYPE_BADGE: Record<Holding['type'], string> = {
  government: 'bg-blue-50 text-blue-700 border-blue-100',
  corporate:  'bg-slate-50 text-slate-700 border-slate-100',
  GRE:        'bg-purple-50 text-purple-700 border-purple-100',
  spv:        'bg-teal-50 text-teal-700 border-teal-100',
  cash:       'bg-gray-50 text-gray-600 border-gray-100',
};

const ROW_BG = (h: Holding) => {
  if (h.isFallenAngel) return 'bg-amber-50/60';
  if (h.isGre)         return 'bg-purple-50/40';
  if (h.type === 'cash') return 'bg-slate-50/40';
  return '';
};

export default function HoldingsTable({ holdings }: Props) {
  const total        = holdings.reduce((s, h) => s + h.mvSgd, 0);
  const wtdDuration  = holdings.reduce((s, h) => s + h.duration * (h.navPct / 100), 0);
  const greHoldings  = holdings.filter((h) => h.isGre);
  const fallenAngels = holdings.filter((h) => h.isFallenAngel);

  return (
    <div>
      <div className="flex items-start justify-between mb-5 flex-wrap gap-3">
        <div>
          <h2 className="text-xl font-bold text-slate-800">Portfolio Holdings</h2>
          <p className="text-sm text-slate-500 mt-0.5">
            {holdings.length} positions across 7 asset classes &mdash; Total NAV: SGD {total.toLocaleString()}M
          </p>
        </div>
        <div className="flex gap-3 text-xs">
          {fallenAngels.length > 0 && (
            <span className="flex items-center gap-1.5 bg-amber-50 border border-amber-100 rounded-lg px-2.5 py-1.5 text-amber-700 font-medium">
              <span className="w-2 h-2 rounded-full bg-amber-400 inline-block" />
              Fallen Angel ({fallenAngels.map((h) => h.id).join(', ')})
            </span>
          )}
          {greHoldings.length > 0 && (
            <span className="flex items-center gap-1.5 bg-purple-50 border border-purple-100 rounded-lg px-2.5 py-1.5 text-purple-700 font-medium">
              <span className="w-2 h-2 rounded-full bg-purple-400 inline-block" />
              GRE ({greHoldings.map((h) => h.id).join(', ')})
            </span>
          )}
        </div>
      </div>

      <div className="bg-white rounded-xl border border-slate-200 shadow-sm overflow-hidden">
        <div className="overflow-x-auto">
          <table className="w-full text-sm">
            <thead>
              <tr className="bg-slate-50 border-b border-slate-200">
                {['ID','Name','Asset Class','Issuer','Type','Parent','Rating','MV (SGD M)','NAV %','Duration'].map((h) => (
                  <th
                    key={h}
                    className={`px-4 py-3 text-[11px] font-bold text-slate-400 uppercase tracking-wider ${
                      ['MV (SGD M)', 'NAV %', 'Duration'].includes(h) ? 'text-right' : 'text-left'
                    } ${'Rating' === h ? 'text-center' : ''}`}
                  >
                    {h}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {holdings.map((h) => (
                <tr key={h.id} className={`hover:bg-slate-50/70 transition-colors ${ROW_BG(h)}`}>
                  <td className="px-4 py-3 font-mono text-xs font-bold text-slate-600">
                    {h.id}
                    {h.isFallenAngel && (
                      <span className="ml-1 text-[9px] bg-amber-100 text-amber-700 px-1 py-0.5 rounded font-bold uppercase">FA</span>
                    )}
                    {h.isGre && (
                      <span className="ml-1 text-[9px] bg-purple-100 text-purple-700 px-1 py-0.5 rounded font-bold uppercase">GRE</span>
                    )}
                  </td>
                  <td className="px-4 py-3 text-slate-800 font-medium max-w-[180px] truncate" title={h.name}>{h.name}</td>
                  <td className="px-4 py-3 text-slate-600 text-xs">{h.assetClass}</td>
                  <td className="px-4 py-3 text-slate-600 text-xs max-w-[160px] truncate" title={h.issuer}>{h.issuer}</td>
                  <td className="px-4 py-3">
                    <span className={`text-[10px] font-bold px-1.5 py-0.5 rounded border ${TYPE_BADGE[h.type]}`}>
                      {h.type.toUpperCase()}
                    </span>
                  </td>
                  <td className="px-4 py-3 text-slate-500 text-xs">{h.parent ?? '—'}</td>
                  <td className="px-4 py-3 text-center">
                    <span className={`text-xs ${RATING_COLOR(h.rating)}`}>{h.rating}</span>
                  </td>
                  <td className="px-4 py-3 text-right font-bold text-slate-800">{h.mvSgd}</td>
                  <td className="px-4 py-3 text-right font-semibold text-slate-600">{h.navPct.toFixed(1)}%</td>
                  <td className="px-4 py-3 text-right text-slate-600">
                    {h.duration.toFixed(1)} yr{h.duration !== 1 ? 's' : ''}
                  </td>
                </tr>
              ))}
            </tbody>
            <tfoot>
              <tr className="bg-slate-50 border-t-2 border-slate-200">
                <td colSpan={7} className="px-4 py-3 text-xs font-bold text-slate-500 uppercase">Total</td>
                <td className="px-4 py-3 text-right font-extrabold text-slate-900">{total}</td>
                <td className="px-4 py-3 text-right font-bold text-slate-700">100.0%</td>
                <td className="px-4 py-3 text-right font-bold text-slate-600">
                  {wtdDuration.toFixed(2)} yrs
                  <span className="block text-[10px] text-slate-400 font-normal">wtd avg</span>
                </td>
              </tr>
            </tfoot>
          </table>
        </div>
      </div>

      <div className="mt-4 grid grid-cols-1 sm:grid-cols-3 gap-3 text-xs text-slate-500">
        <div className="bg-amber-50 border border-amber-100 rounded-lg p-3">
          <p className="font-bold text-amber-700 mb-1">⚠ COR-05: Fallen Angel</p>
          <p>
            Marina Bay Resorts was downgraded from BBB- to BB after purchase. Under{' '}
            <strong>Firm B</strong> convention (<code>non_ig.include_fallen_angels=true</code>), this
            6% position contributes to the non-IG aggregate, causing a breach.
          </p>
        </div>
        <div className="bg-purple-50 border border-purple-100 rounded-lg p-3">
          <p className="font-bold text-purple-700 mb-1">◈ COR-03 + COR-04: GRE Group</p>
          <p>
            Redhill Power (7%) and Redhill Transport (6%) share parent{' '}
            <strong>Redhill Holdings</strong>. Under <strong>Firm B</strong> (
            <code>gre_concentration.aggregation=parent</code>), combined = 13%, breaching the 12%
            limit.
          </p>
        </div>
        <div className="bg-slate-50 border border-slate-200 rounded-lg p-3">
          <p className="font-bold text-slate-600 mb-1">◉ COR-01: At Limit</p>
          <p>
            Changi Logistics (8%) sits exactly at the single-issuer concentration limit of 8% for
            both Firm A and Firm B. Status: <strong>AT LIMIT</strong> in both cases.
          </p>
        </div>
      </div>
    </div>
  );
}
