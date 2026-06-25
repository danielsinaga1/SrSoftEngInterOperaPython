/// <reference types="vite/client" />
import type {
  Figure,
  Holding,
  FirmConfig,
  ReconciliationOutput,
  AuditEvent,
  FirmId,
} from '../types';

// In production set VITE_API_URL to the backend origin (e.g. http://localhost:8000).
// In dev the Vite proxy rewrites /api/* to the backend, so BASE stays empty.
const BASE = (import.meta.env.VITE_API_URL as string | undefined) ?? '';

async function get<T>(path: string): Promise<T> {
  const res = await fetch(`${BASE}${path}`);
  if (!res.ok) throw new Error(`API ${res.status}: ${path}`);
  return res.json() as Promise<T>;
}

export const api = {
  figures:        (firm: FirmId) => get<Figure[]>(`/api/figures/${firm}`),
  reconciliation: (firm: FirmId) => get<ReconciliationOutput>(`/api/reconciliation/${firm}`),
  audit:          (firm: FirmId) => get<AuditEvent[]>(`/api/audit/${firm}`),
  holdings:       ()             => get<Holding[]>('/api/holdings'),
  config:         (firm: FirmId) => get<FirmConfig>(`/api/config/${firm}`),
};
