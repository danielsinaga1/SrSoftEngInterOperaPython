import type { Status } from '../types';

interface Props {
  status: Status;
  size?: 'sm' | 'md';
}

const STATUS_STYLES: Record<Status, { bg: string; text: string; dot: string }> = {
  OK: { bg: 'bg-emerald-50', text: 'text-emerald-700', dot: 'bg-emerald-500' },
  BREACH: { bg: 'bg-red-50', text: 'text-red-700', dot: 'bg-red-500' },
  'AT LIMIT': { bg: 'bg-amber-50', text: 'text-amber-700', dot: 'bg-amber-500' },
  ERROR: { bg: 'bg-red-50', text: 'text-red-700', dot: 'bg-red-500' },
};

export default function StatusBadge({ status, size = 'md' }: Props) {
  const styles = STATUS_STYLES[status];
  const sizeClasses = size === 'sm' ? 'text-xs px-1.5 py-0.5' : 'text-sm px-2.5 py-1';

  return (
    <span
      className={`inline-flex items-center gap-1.5 rounded-full font-semibold ${styles.bg} ${styles.text} ${sizeClasses}`}
    >
      <span className={`inline-block w-1.5 h-1.5 rounded-full flex-shrink-0 ${styles.dot}`} />
      {status}
    </span>
  );
}
