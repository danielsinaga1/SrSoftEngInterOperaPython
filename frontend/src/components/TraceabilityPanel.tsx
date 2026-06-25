import GraphPathRenderer from './GraphPathRenderer';
import type { Figure } from '../types';

interface Props {
  figure: Figure;
  onClose: () => void;
}

const CONFIDENCE_COLOR = (c: number) => {
  if (c >= 0.95) return 'text-emerald-600';
  if (c >= 0.80) return 'text-amber-600';
  return 'text-red-600';
};

export default function TraceabilityPanel({ figure, onClose }: Props) {
  const conf = figure.citation.extractionConfidence;

  return (
    <div className="mt-6 bg-white rounded-xl border border-slate-200 shadow-md overflow-hidden">
      <div className="flex items-center justify-between px-5 py-3 bg-gradient-to-r from-indigo-50 to-slate-50 border-b border-slate-200">
        <div>
          <h3 className="text-sm font-bold text-slate-800">
            Traceability &mdash; {figure.label}
          </h3>
          <p className="text-xs text-slate-500 mt-0.5">
            Knowledge graph traversal path + regulatory source citation
          </p>
        </div>
        <button
          onClick={onClose}
          className="text-slate-400 hover:text-slate-700 hover:bg-slate-100 p-1.5 rounded-md transition-colors text-sm"
          aria-label="Close"
        >
          ✕
        </button>
      </div>

      <div className="p-5 space-y-5">
        <div>
          <h4 className="text-xs font-bold text-slate-400 uppercase tracking-widest mb-2.5">
            Graph Traversal Path
          </h4>
          <div className="bg-slate-50 rounded-lg p-4 border border-slate-100 overflow-x-auto">
            <GraphPathRenderer path={figure.graphPath} />
          </div>
          <p className="text-xs text-slate-400 mt-1.5 italic">
            Every node and edge carries a Provenance record (source doc · page · chunk_id · ingestedAt).
          </p>
        </div>

        <div>
          <h4 className="text-xs font-bold text-slate-400 uppercase tracking-widest mb-2.5">
            Regulatory Source Citation
          </h4>
          <div className="bg-slate-50 rounded-lg p-4 border border-slate-100 space-y-3">
            <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
              <div>
                <p className="text-[10px] text-slate-400 uppercase tracking-wider font-semibold">Document</p>
                <p className="text-sm text-slate-800 font-medium mt-0.5 break-all">
                  {figure.citation.sourceDoc}
                </p>
              </div>
              <div>
                <p className="text-[10px] text-slate-400 uppercase tracking-wider font-semibold">Page</p>
                <p className="text-sm text-slate-800 font-bold mt-0.5">{figure.citation.page}</p>
              </div>
              <div>
                <p className="text-[10px] text-slate-400 uppercase tracking-wider font-semibold">Chunk ID</p>
                <p className="text-sm text-slate-800 font-mono mt-0.5">{figure.citation.chunkId}</p>
              </div>
              <div>
                <p className="text-[10px] text-slate-400 uppercase tracking-wider font-semibold">
                  Extraction Confidence
                </p>
                <p className={`text-sm font-bold mt-0.5 ${CONFIDENCE_COLOR(conf)}`}>
                  {(conf * 100).toFixed(0)}%
                  {conf < 0.80 && (
                    <span className="ml-1 text-[10px] bg-amber-100 text-amber-700 px-1 py-0.5 rounded font-medium">
                      FLAGGED
                    </span>
                  )}
                </p>
              </div>
            </div>
            <div className="pt-3 border-t border-slate-200">
              <p className="text-[10px] text-slate-400 uppercase tracking-wider font-semibold mb-1">
                Passage Summary
              </p>
              <p className="text-sm text-slate-700 italic">
                &ldquo;{figure.citation.passageSummary}&rdquo;
              </p>
            </div>
            <div className="pt-2 border-t border-slate-100">
              <p className="text-[10px] text-slate-400 uppercase tracking-wider font-semibold mb-1">
                Reference URI
              </p>
              <code className="text-xs text-indigo-600 font-mono">
                {figure.citation.sourceDoc}#p{figure.citation.page}/{figure.citation.chunkId}
              </code>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
