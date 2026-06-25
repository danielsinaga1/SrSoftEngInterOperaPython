export type Status = 'OK' | 'BREACH' | 'AT LIMIT' | 'ERROR';
export type FirmId = 'A' | 'B';
export type TabId = 'dashboard' | 'holdings' | 'comparison' | 'reconciliation' | 'audit';

export interface Citation {
  sourceDoc: string;
  page: number;
  chunkId: string;
  passageSummary: string;
  extractionConfidence: number;
}

export interface Figure {
  id: string;
  label: string;
  value: string;
  rawValue: number;
  status: Status;
  limit: string;
  utilization: string;
  utilizationPct: number;
  graphPath: string;
  citation: Citation;
  category: 'allocation' | 'concentration' | 'risk';
}

export interface ReconciliationRow {
  figure: string;
  metric: string;
  computedValue: string;
  expectedValue: string;
  delta: string;
  computedStatus: Status;
  expectedStatus: Status;
  pass: boolean;
}

export interface TraceabilityRow {
  figure: string;
  hasGraphPath: boolean;
  hasCitation: boolean;
  source: string;
  pass: boolean;
}

export interface FirewallResult {
  pass: boolean;
  violations: string[];
  allowedCount: number;
}

export interface ReconciliationOutput {
  allPass: boolean;
  rows: ReconciliationRow[];
  traceability: {
    allPass: boolean;
    rows: TraceabilityRow[];
  };
  firewall: FirewallResult;
}

export interface Holding {
  id: string;
  name: string;
  assetClass: string;
  issuer: string;
  type: 'government' | 'corporate' | 'GRE' | 'spv' | 'cash';
  parent?: string;
  rating: string;
  mvSgd: number;
  navPct: number;
  duration: number;
  isFallenAngel?: boolean;
  isGre?: boolean;
}

export interface FirmConfig {
  id: FirmId;
  name: string;
  nonIgIncludeFallenAngels: boolean;
  greAggregation: 'issuer' | 'parent';
  utilizationFormat: 'percent' | 'bps_truncated';
  percentDecimals: number;
  durationDecimals: number;
  reviewConfidenceThreshold: number;
}

export interface AuditEvent {
  id: string;
  timestamp: string;
  event: string;
  category: 'info' | 'success' | 'warning' | 'compute' | 'security';
  details: Record<string, string | number | boolean | string[]>;
  hash?: string;
}
