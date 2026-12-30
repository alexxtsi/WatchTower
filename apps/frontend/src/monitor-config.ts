export interface MonitorConfig {
  name: string;
  url: string;
  description: string;
  method: 'GET' | 'HEAD';
  timeout_seconds: number;
  expected_status_code: number | null;
  interval_seconds: number;
  enabled: boolean;
  failure_threshold: number;
}

export function monitorForm(m?: MonitorConfig): MonitorConfig {
  return {
    name: m?.name ?? '', url: m?.url ?? '', description: m?.description ?? '',
    method: m?.method ?? 'GET', timeout_seconds: m?.timeout_seconds ?? 3,
    expected_status_code: m?.expected_status_code ?? null,
    interval_seconds: m?.interval_seconds ?? 60, enabled: m?.enabled ?? true,
    failure_threshold: m?.failure_threshold ?? 3,
  };
}

export function matchesMonitor(m: MonitorConfig & { status: string; policy_blocked?: string | null }, search: string, status: string): boolean {
  const text = search.trim().toLowerCase();
  return (!status || status === (!m.enabled ? 'paused' : m.policy_blocked ? 'blocked' : m.status)) &&
    [m.name, m.url].some(value => value.toLowerCase().includes(text));
}

export function formError(m: MonitorConfig, originalUrl?: string): string {
  if (!m.name.trim()) return 'Enter a monitor name.';
  try {
    const url = new URL(m.url);
    if (url.username || url.password || url.search || url.hash) return 'Remove credentials, query parameters and fragments from the target.';
    if (m.url !== originalUrl && !['http:', 'https:'].includes(url.protocol)) return 'Use an HTTP or HTTPS target.';
  } catch { return 'Enter a complete target URL.'; }
  for (const [value, min, max, label] of [
    [m.interval_seconds, 10, 3600, 'Interval'], [m.timeout_seconds, 1, 30, 'Timeout'],
    [m.failure_threshold, 1, 100, 'Failure threshold'],
    [m.expected_status_code ?? 200, 100, 599, 'Expected HTTP status'],
  ] as const) {
    if (!Number.isInteger(value) || value < min || value > max) return `${label} must be a whole number from ${min} to ${max}.`;
  }
  return '';
}
