const PIPELINE_STEPS = [
  '① Ingest PDF + CSV',
  '② Build Knowledge Graph',
  '③ Review Gate',
  '④ Compute Figures',
  '⑤ Reconcile',
  '⑥ Traceability',
  '⑦ Narrative Firewall',
  '⑧ Write Outputs',
];

export default function Header() {
  return (
    <header className="bg-gradient-to-br from-indigo-950 to-indigo-900 text-white">
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-6">
        <div className="flex flex-col sm:flex-row sm:items-start sm:justify-between gap-4">
          <div className="flex items-start gap-3">
            <div className="bg-indigo-700 rounded-lg p-2.5 flex-shrink-0">
              <span className="text-white text-2xl leading-none">◈</span>
            </div>
            <div>
              <h1 className="text-2xl font-extrabold text-white tracking-tight">
                InterOpera Compliance
              </h1>
              <p className="text-indigo-300 text-sm mt-0.5">
                Audit-Defensible Fund Compliance Reporting System
              </p>
            </div>
          </div>

          <div className="text-right text-sm sm:flex-shrink-0">
            <p className="font-bold text-white text-base">Meridian Fixed Income Fund</p>
            <p className="text-indigo-300 mt-0.5">NAV: SGD 100,000,000</p>
            <p className="text-indigo-300">13 Positions &middot; 7 Asset Classes</p>
            <p className="text-indigo-500 text-xs mt-1 font-mono">
              Java 17 &middot; Zero Dependencies &middot; BigDecimal Deterministic
            </p>
          </div>
        </div>

        <div className="mt-5 flex flex-wrap gap-1.5">
          {PIPELINE_STEPS.map((step) => (
            <span
              key={step}
              className="inline-flex items-center px-2.5 py-1 rounded-full text-[11px] font-medium bg-indigo-800/60 text-indigo-200 border border-indigo-700/50"
            >
              {step}
            </span>
          ))}
        </div>
      </div>
    </header>
  );
}
