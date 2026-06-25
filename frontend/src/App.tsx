import { useState, useEffect } from 'react';
import Header from './components/Header';
import ComplianceDashboard from './components/ComplianceDashboard';
import HoldingsTable from './components/HoldingsTable';
import FirmComparison from './components/FirmComparison';
import ReconciliationView from './components/ReconciliationView';
import AuditLogView from './components/AuditLogView';
import { api } from './api/client';
import type {
  Figure,
  Holding,
  FirmConfig,
  ReconciliationOutput,
  AuditEvent,
  FirmId,
  TabId,
} from './types';

interface Tab {
  id: TabId;
  label: string;
  description: string;
}

const TABS: Tab[] = [
  { id: 'dashboard',     label: 'Compliance Dashboard', description: '13 regulatory figures' },
  { id: 'holdings',      label: 'Portfolio Holdings',   description: '13 positions' },
  { id: 'comparison',    label: 'Firm A vs B',          description: '3 config differences' },
  { id: 'reconciliation',label: 'Reconciliation',       description: 'computed vs. expected' },
  { id: 'audit',         label: 'Audit Log',            description: 'hash-chained JSONL' },
];

interface FirmData {
  figures:        Figure[];
  reconciliation: ReconciliationOutput;
  audit:          AuditEvent[];
  config:         FirmConfig;
}

interface AppData {
  holdings: Holding[];
  A: FirmData;
  B: FirmData;
}

function Spinner() {
  return (
    <div className="flex flex-col items-center justify-center min-h-[40vh] gap-4">
      <div className="w-10 h-10 border-4 border-indigo-200 border-t-indigo-600 rounded-full animate-spin" />
      <p className="text-sm text-slate-500">Running compliance engine…</p>
    </div>
  );
}

function ErrorBanner({ message }: { message: string }) {
  return (
    <div className="rounded-xl border border-red-200 bg-red-50 p-6 text-center">
      <p className="text-red-700 font-semibold mb-1">Failed to load data</p>
      <p className="text-red-500 text-sm font-mono">{message}</p>
      <p className="text-xs text-slate-400 mt-3">
        Make sure the API server is running: <code>uvicorn api:app --reload --port 8000</code>
      </p>
    </div>
  );
}

export default function App() {
  const [activeTab,    setActiveTab]    = useState<TabId>('dashboard');
  const [selectedFirm, setSelectedFirm] = useState<FirmId>('A');
  const [data,         setData]         = useState<AppData | null>(null);
  const [loading,      setLoading]      = useState(true);
  const [error,        setError]        = useState<string | null>(null);

  useEffect(() => {
    setLoading(true);
    Promise.all([
      api.holdings(),
      api.figures('A'),
      api.reconciliation('A'),
      api.audit('A'),
      api.config('A'),
      api.figures('B'),
      api.reconciliation('B'),
      api.audit('B'),
      api.config('B'),
    ])
      .then(([holdings, figA, reconA, auditA, cfgA, figB, reconB, auditB, cfgB]) => {
        setData({
          holdings,
          A: { figures: figA, reconciliation: reconA, audit: auditA, config: cfgA },
          B: { figures: figB, reconciliation: reconB, audit: auditB, config: cfgB },
        });
      })
      .catch((e: Error) => setError(e.message))
      .finally(() => setLoading(false));
  }, []);

  const firmData = data ? data[selectedFirm] : null;

  return (
    <div className="min-h-screen bg-slate-50">
      <Header />

      <div className="bg-white border-b border-slate-200 sticky top-0 z-20 shadow-sm">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
          <nav className="flex overflow-x-auto">
            {TABS.map((tab) => {
              const isActive = activeTab === tab.id;
              return (
                <button
                  key={tab.id}
                  onClick={() => setActiveTab(tab.id)}
                  className={`flex-shrink-0 flex flex-col items-start px-4 py-3 border-b-2 text-left transition-colors ${
                    isActive
                      ? 'border-indigo-600 text-indigo-700'
                      : 'border-transparent text-slate-500 hover:text-slate-700 hover:border-slate-300'
                  }`}
                >
                  <span className={`text-sm font-semibold ${isActive ? 'text-indigo-700' : ''}`}>
                    {tab.label}
                  </span>
                  <span className="text-[10px] text-slate-400 mt-0.5">{tab.description}</span>
                </button>
              );
            })}
          </nav>
        </div>
      </div>

      <main className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-8">
        {loading && <Spinner />}
        {!loading && error && <ErrorBanner message={error} />}
        {!loading && data && firmData && (
          <>
            {activeTab === 'dashboard' && (
              <ComplianceDashboard
                selectedFirm={selectedFirm}
                onFirmChange={setSelectedFirm}
                figures={firmData.figures}
                config={firmData.config}
              />
            )}
            {activeTab === 'holdings' && (
              <HoldingsTable holdings={data.holdings} />
            )}
            {activeTab === 'comparison' && (
              <FirmComparison
                figuresA={data.A.figures}
                figuresB={data.B.figures}
                configA={data.A.config}
                configB={data.B.config}
              />
            )}
            {activeTab === 'reconciliation' && (
              <ReconciliationView
                selectedFirm={selectedFirm}
                onFirmChange={setSelectedFirm}
                reconciliation={firmData.reconciliation}
              />
            )}
            {activeTab === 'audit' && (
              <AuditLogView
                selectedFirm={selectedFirm}
                onFirmChange={setSelectedFirm}
                auditEvents={firmData.audit}
              />
            )}
          </>
        )}
      </main>

      <footer className="border-t border-slate-200 bg-white mt-8">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-4 flex flex-wrap items-center gap-4 justify-between text-xs text-slate-400">
          <div className="flex items-center gap-2">
            <span className="text-indigo-500 font-bold text-sm">◈</span>
            <span>InterOpera Compliance &mdash; Meridian Fixed Income Fund</span>
          </div>
          <div className="flex gap-4">
            <span>Python 3.11 &middot; FastAPI</span>
            <span>Decimal Deterministic</span>
            <span>SHA-256 Audit Chain</span>
            <span>PDF + CSV Ingestion</span>
          </div>
        </div>
      </footer>
    </div>
  );
}
