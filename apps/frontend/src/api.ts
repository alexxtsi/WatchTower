import { Injectable } from '@angular/core';

export interface Monitor {
  id: number;
  name: string;
  url: string;
  interval_seconds: number;
  enabled: boolean;
  status: string;
  next_due_at: string | null;
  paused_at: string | null;
  last_checked_at: string | null;
  failure_threshold: number;
}

export interface Observation {
  scheduled_at: string | null;
  execution_id: string;
  url: string;
  checked_at: string;
  healthy: boolean;
  status_code: number | null;
  elapsed_ms: number;
  error: string | null;
}

export interface Incident {
  id: number;
  monitor_id: number;
  monitor_name: string;
  status: 'active' | 'resolved';
  opened_at: string;
  recovered_at: string | null;
  threshold: number;
  failure_reason: string | null;
  opening_execution_id: string | null;
  recovery_execution_id: string | null;
  duration_seconds: number | null;
}

export interface NotificationDelivery {
  id: number;
  incident_id: number | null;
  monitor_id: number | null;
  monitor_name: string | null;
  event: 'incident_opened' | 'incident_resolved' | 'test';
  status: 'pending' | 'sent' | 'failed';
  attempt_count: number;
  created_at: string;
  sent_at: string | null;
  last_attempt_at: string | null;
  sanitized_error: string | null;
}

export interface NotificationSummary {
  configured: boolean;
  notifications: NotificationDelivery[];
}

export interface IncidentSummary {
  active_count: number;
  incidents: Incident[];
}

export class ApiError extends Error {
  constructor(readonly status: number, message: string) {
    super(message);
  }
}

interface SessionResponse {
  username: string;
  csrf_token: string;
}

@Injectable({ providedIn: 'root' })
export class WatchTowerApi {
  private readonly monitorsUrl = '/api/v1/monitors';
  private readonly authUrl = '/api/v1/auth';
  private readonly incidentsUrl = '/api/v1/incidents';
  private readonly notificationsUrl = '/api/v1/notifications';
  private csrfToken: string | null = null;

  async currentSession(): Promise<string | null> {
    try {
      return this.rememberSession(await this.request<SessionResponse>(`${this.authUrl}/session`));
    } catch (error) {
      if (error instanceof ApiError && error.status === 401) {
        this.csrfToken = null;
        return null;
      }
      throw error;
    }
  }

  async login(username: string, password: string): Promise<string> {
    const data = await this.request<SessionResponse>(
      `${this.authUrl}/login`,
      'POST',
      { username, password },
    );
    return this.rememberSession(data);
  }

  async logout(): Promise<void> {
    await this.request<void>(`${this.authUrl}/logout`, 'POST', undefined, true);
    this.csrfToken = null;
  }

  getMonitors(): Promise<Monitor[]> {
    return this.request<Monitor[]>(this.monitorsUrl);
  }

  createMonitor(monitor: Omit<Monitor, 'id' | 'status' | 'next_due_at' | 'paused_at' | 'last_checked_at'>): Promise<Monitor> {
    return this.request<Monitor>(this.monitorsUrl, 'POST', monitor, true);
  }

  updateMonitor(id: number, monitor: Omit<Monitor, 'id' | 'status' | 'next_due_at' | 'paused_at' | 'last_checked_at'>): Promise<Monitor> {
    return this.request<Monitor>(`${this.monitorsUrl}/${id}`, 'PUT', monitor, true);
  }

  deleteMonitor(id: number): Promise<void> {
    return this.request<void>(`${this.monitorsUrl}/${id}`, 'DELETE', undefined, true);
  }

  runCheck(id: number): Promise<Observation> {
    return this.request<Observation>(`${this.monitorsUrl}/${id}/check`, 'POST', undefined, true);
  }

  history(id: number): Promise<Observation[]> {
    return this.request<Observation[]>(`${this.monitorsUrl}/${id}/history`);
  }

  incidents(): Promise<IncidentSummary> {
    return this.request<IncidentSummary>(this.incidentsUrl);
  }

  activeIncidents(): Promise<Incident[]> {
    return this.request<Incident[]>(`${this.incidentsUrl}/active`);
  }

  notificationHistory(): Promise<NotificationSummary> {
    return this.request<NotificationSummary>(this.notificationsUrl);
  }

  sendTestNotification(): Promise<NotificationDelivery> {
    return this.request<NotificationDelivery>(`${this.notificationsUrl}/test`, 'POST', undefined, true);
  }

  incidentHistory(): Promise<Incident[]> {
    return this.request<Incident[]>(`${this.incidentsUrl}/history`);
  }

  clearSession(): void {
    this.csrfToken = null;
  }

  private rememberSession(data: SessionResponse): string {
    if (typeof data?.username !== 'string' || typeof data.csrf_token !== 'string' ||
        !data.username || !data.csrf_token) {
      throw new ApiError(502, 'Invalid session response.');
    }
    this.csrfToken = data.csrf_token;
    return data.username;
  }

  private async request<T>(
    url: string,
    method = 'GET',
    body?: object,
    csrf = false,
  ): Promise<T> {
    const headers: Record<string, string> = {};
    if (body) headers['Content-Type'] = 'application/json';
    if (csrf && this.csrfToken) headers['X-CSRF-Token'] = this.csrfToken;

    const response = await fetch(url, {
      method,
      credentials: 'same-origin',
      cache: 'no-store',
      headers,
      body: body ? JSON.stringify(body) : undefined,
    });

    const contentType = response.headers.get('content-type')?.toLowerCase() ?? '';
    const data = response.status === 204
      ? null
      : contentType.includes('json')
        ? await response.json()
        : await response.text();
    if (!response.ok) {
      const message = typeof data === 'object' && typeof data?.detail === 'string'
        ? data.detail
        : typeof data === 'string' && data.trim()
          ? data.slice(0, 200)
          : `Request failed (${response.status}).`;
      throw new ApiError(response.status, message);
    }
    return data as T;
  }
}
