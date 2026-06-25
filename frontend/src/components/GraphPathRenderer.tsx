interface GraphNodeEl {
  label: string;
  id: string;
}

interface GraphEdgeEl {
  rel: string;
  direction: 'forward' | 'backward';
}

type GraphElement =
  | { type: 'node'; node: GraphNodeEl }
  | { type: 'edge'; edge: GraphEdgeEl };

const NODE_COLORS: Record<string, { bg: string; text: string; border: string }> = {
  Position: { bg: 'bg-blue-50', text: 'text-blue-800', border: 'border-blue-200' },
  AssetClass: { bg: 'bg-purple-50', text: 'text-purple-800', border: 'border-purple-200' },
  Issuer: { bg: 'bg-emerald-50', text: 'text-emerald-800', border: 'border-emerald-200' },
  Aggregate: { bg: 'bg-orange-50', text: 'text-orange-800', border: 'border-orange-200' },
  ConcentrationRule: { bg: 'bg-red-50', text: 'text-red-800', border: 'border-red-200' },
  RiskMetric: { bg: 'bg-teal-50', text: 'text-teal-800', border: 'border-teal-200' },
  Fund: { bg: 'bg-indigo-50', text: 'text-indigo-800', border: 'border-indigo-200' },
  default: { bg: 'bg-slate-50', text: 'text-slate-700', border: 'border-slate-200' },
};

function parseGraphPath(path: string): GraphElement[] {
  const elements: GraphElement[] = [];
  const regex = /(\([^)]+\))|(-\[:[A-Z_]+\]->)|(<-\[:[A-Z_]+\]-)/g;
  let match: RegExpExecArray | null;

  while ((match = regex.exec(path)) !== null) {
    const token = match[0];

    if (token.startsWith('(')) {
      const inner = token.slice(1, -1);
      const colonIdx = inner.indexOf(':');
      const label = inner.substring(0, colonIdx);
      const id = inner.substring(colonIdx + 1);
      elements.push({ type: 'node', node: { label, id } });
    } else if (token.startsWith('-')) {
      const rel = token.match(/:([A-Z_]+)/)?.[1] ?? '';
      elements.push({ type: 'edge', edge: { rel, direction: 'forward' } });
    } else if (token.startsWith('<')) {
      const rel = token.match(/:([A-Z_]+)/)?.[1] ?? '';
      elements.push({ type: 'edge', edge: { rel, direction: 'backward' } });
    }
  }

  return elements;
}

interface Props {
  path: string;
}

export default function GraphPathRenderer({ path }: Props) {
  const elements = parseGraphPath(path);

  if (elements.length === 0) {
    return <code className="text-sm text-slate-600 font-mono break-all">{path}</code>;
  }

  return (
    <div className="flex flex-wrap items-center gap-1 font-mono text-xs leading-relaxed">
      {elements.map((el, i) => {
        if (el.type === 'node') {
          const colors = NODE_COLORS[el.node.label] ?? NODE_COLORS.default;
          return (
            <span
              key={i}
              className={`inline-flex items-center px-2 py-1 rounded border ${colors.bg} ${colors.text} ${colors.border}`}
              title={el.node.label}
            >
              <span className="font-bold opacity-70 text-[10px] mr-1">{el.node.label}</span>
              <span className="opacity-50 mr-0.5">:</span>
              <span className="font-semibold">{el.node.id}</span>
            </span>
          );
        } else {
          const isForward = el.edge.direction === 'forward';
          return (
            <span key={i} className="inline-flex items-center gap-0.5 text-slate-400">
              {!isForward && <span className="font-bold">←</span>}
              <span className="bg-slate-100 text-slate-500 px-1.5 py-0.5 rounded text-[10px] font-medium">
                {el.edge.rel}
              </span>
              {isForward && <span className="font-bold">→</span>}
            </span>
          );
        }
      })}
    </div>
  );
}
