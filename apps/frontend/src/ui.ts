import type { Incident, Monitor, Observation } from './api';

export type MonitorStatus = 'up' | 'down' | 'paused' | 'pending';

export function monitorStatus(monitor: Monitor): MonitorStatus {
  if (!monitor.enabled) return 'paused';
  return monitor.status === 'up' || monitor.status === 'down' ? monitor.status : 'pending';
}

export function statusLabel(status: string): string {
  switch (status) {
    case 'up': return 'UP';
    case 'down': return 'DOWN';
    case 'paused': return 'PAUSED';
    case 'pending': return 'PENDING';
    case 'active': return 'ACTIVE';
    case 'resolved': return 'RESOLVED';
    case 'sent': return 'SENT';
    case 'failed': return 'FAILED';
    default: return status.toUpperCase();
  }
}

export function monitorType(monitor: Pick<Monitor, 'url'>): string {
  return monitor.url.toLowerCase().startsWith('tcp://') ? 'TCP (legacy)' : 'HTTP / HTTPS';
}

export function isStale(monitor: Monitor): boolean {
  return monitor.enabled && !!monitor.next_due_at && Date.parse(monitor.next_due_at) < Date.now();
}

export function checkFailure(error: string | null, statusCode?: number | null): string {
  if (!error) return statusCode ? `HTTP ${statusCode}` : 'No details available';
  const messages: Record<string, string> = {
    timeout: 'Check timed out',
    http_status: statusCode ? `Unexpected HTTP status (${statusCode})` : 'Unexpected HTTP status',
    connection_error: 'Could not connect to target',
    request_error: 'Request could not be completed',
    connection_refused: 'Connection refused',
  };
  return messages[error] ?? error;
}

export function checkResult(observation: Pick<Observation, 'healthy' | 'error' | 'status_code'>): string {
  return observation.healthy ? 'Healthy' : checkFailure(observation.error, observation.status_code);
}

export function incidentDuration(incident: Incident): string {
  const start = Date.parse(incident.opened_at);
  const end = incident.recovered_at ? Date.parse(incident.recovered_at) : Date.now();
  if (!Number.isFinite(start) || !Number.isFinite(end)) return 'Unknown';
  const seconds = Math.max(0, Math.floor((end - start) / 1000));
  if (seconds < 60) return `${seconds}s`;
  const minutes = Math.floor(seconds / 60);
  if (minutes < 60) return `${minutes}m ${seconds % 60}s`;
  const hours = Math.floor(minutes / 60);
  const days = Math.floor(hours / 24);
  if (days > 0) return `${days}d ${hours % 24}h`;
  return `${hours}h ${minutes % 60}m`;
}

export function eventLabel(event: string): string {
  switch (event) {
    case 'incident_opened': return 'Incident opened';
    case 'incident_resolved': return 'Incident resolved';
    case 'test': return 'Test notification';
    default: return event;
  }
}

export function percent(healthy: number, total: number): string {
  return total ? `${((healthy / total) * 100).toFixed(1)}%` : '—';
}

export function averageMs(values: number[]): string {
  if (!values.length) return '—';
  return `${(values.reduce((sum, value) => sum + value, 0) / values.length).toFixed(0)} ms`;
}

export function isUnauthorized(error: unknown): boolean {
  return typeof error === 'object' && error !== null && 'status' in error && (error as { status: number }).status === 401;
}

export function errorMessage(error: unknown, fallback = 'Unable to load data. Try again.'): string {
  return error instanceof Error && error.message ? error.message : fallback;
}
