import { useState } from 'react';
import MetricCard from './MetricCard';
import TraceabilityPanel from './TraceabilityPanel';
import type { Figure, FirmConfig, FirmId } from '../types';

interface Props {
  selectedFirm: FirmId;
  onFirmChange: (firm: FirmId) => void;
  figures:      Figure[];
  config:       FirmConfig;
}

export default function ComplianceDashboard({ selectedFirm, onFirmChange, figures, config }: Props) {
  const [selectedFigure, setSelectedFigure] = useState<Figure | null>(null);

  const handleCardClick = (figure: Figure) => {
    setSelectedFigure((prev) => (prev?.id === figure.id ? null : figure));
  };

  const handleFirmChange = (firm: FirmId) => {
    setSelectedFigure(null);
    onFirmChange(firm);
  };

  const breachCount  = figures.filter((f) => f.status === 'BREACH').length;
  const atLimitCount = figures.filter((f) => f.status === 'AT LIMIT').length;
  const okCount      = figures.filter((f) => f.status === 'OK').length;

  return (
    <div>
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 mb-5">
        <div>
          <h2 className="text-xl font-bold text-slate-800">Compliance Metrics</h2>
          <p className="text-sm text-slate-500 mt-0.5">
            {figures.length} regulatory figures &mdash; Meridian Fixed Income Fund
          </p>
        </div>

        <div className="flex bg-slate-100 rounded-lg p-1 self-start">
          {(['A', 'B'] as FirmId[]).map((firm) => (
            <button
              key={firm}
              onClick={() => handleFirmChange(firm)}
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

      <div className="flex flex-wrap items-center gap-3 mb-5">
        <div className="flex items-center gap-2 bg-emerald-50 border border-emerald-100 rounded-lg px-3 py-2">
          <span className="text-2xl font-extrabold text-emerald-500 leading-none">{okCount}</span>
          <span className="text-emerald-700 text-sm font-medium">OK</span>
        </div>
        <div className="flex items-center gap-2 bg-amber-50 border border-amber-100 rounded-lg px-3 py-2">
          <span className="text-2xl font-extrabold text-amber-500 leading-none">{atLimitCount}</span>
          <span className="text-amber-700 text-sm font-medium">At Limit</span>
        </div>
        <div className="flex items-center gap-2 bg-red-50 border border-red-100 rounded-lg px-3 py-2">
          <span className="text-2xl font-extrabold text-red-500 leading-none">{breachCount}</span>
          <span className="text-red-700 text-sm font-medium">
            {breachCount === 1 ? 'Breach' : 'Breaches'}
          </span>
        </div>

        <div className="ml-auto flex flex-wrap items-center gap-2 text-xs bg-slate-50 border border-slate-200 rounded-lg px-3 py-2">
          <span className="font-bold text-slate-700">{config.name}</span>
          <span className="text-slate-300">|</span>
          <span className="text-slate-500">
            Fallen Angels:{' '}
            <span
              className={`font-semibold ${
                config.nonIgIncludeFallenAngels ? 'text-amber-600' : 'text-slate-600'
              }`}
            >
              {config.nonIgIncludeFallenAngels ? 'Included' : 'Excluded'}
            </span>
          </span>
          <span className="text-slate-300">|</span>
          <span className="text-slate-500">
            GRE:{' '}
            <span
              className={`font-semibold ${
                config.greAggregation === 'parent' ? 'text-amber-600' : 'text-slate-600'
              }`}
            >
              {config.greAggregation}
            </span>
          </span>
          <span className="text-slate-300">|</span>
          <span className="text-slate-500">
            Util:{' '}
            <span className="font-semibold text-slate-600">{config.utilizationFormat}</span>
          </span>
        </div>
      </div>

      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4 gap-4">
        {figures.map((figure) => (
          <MetricCard
            key={figure.id}
            figure={figure}
            isSelected={selectedFigure?.id === figure.id}
            onClick={() => handleCardClick(figure)}
          />
        ))}
      </div>

      {selectedFigure && (
        <TraceabilityPanel
          figure={selectedFigure}
          onClose={() => setSelectedFigure(null)}
        />
      )}

      <p className="text-center text-xs text-slate-400 mt-6">
        Click any metric card to view its knowledge graph traversal path and regulatory source citation.
      </p>
    </div>
  );
}
