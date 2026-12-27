export interface Monitor {
  id: number;
  name: string;
  url: string;
  interval_seconds: number;
  enabled: boolean;
  status: string;
}

export interface Observation {
  execution_id: string;
  url: string;
  checked_at: string;
  healthy: boolean;
  status_code: number | null;
  elapsed_ms: number;
  error: string | null;
}

export class ApiError extends Error {
  constructor(readonly status: number, message: string) {
    super(message);
  }
}

export class WatchTowerApi {
  private readonly monitorsUrl = '/api/v1/monitors';
  private readonly authUrl = '/api/v1/auth';

  async currentSession(): Promise<string | null> {
    try {
      const data = await this.request<{ username?: unknown }>(`${this.authUrl}/session`);
      if (typeof data.username !== 'string' || !data.username) {
        throw new Error('Invalid authentication response.');
      }
      return data.username;
    } catch (error) {
      if (error instanceof ApiError && error.status === 401) return null;
      throw error;
    }
  }

  async login(username: string, password: string): Promise<string> {
    const data = await this.request<{ username?: unknown }>(`${this.authUrl}/login`, 'POST', {
      username,
      password
    });
    if (typeof data.username !== 'string' || !data.username) {
      throw new Error('Invalid authentication response.');
    }
    return data.username;
  }

  logout(): Promise<void> {
    return this.request<void>(`${this.authUrl}/logout`, 'POST');
  }

  getMonitors(): Promise<Monitor[]> {
    return this.request<Monitor[]>(this.monitorsUrl);
  }

  createMonitor(monitor: Omit<Monitor, 'id' | 'status'>): Promise<Monitor> {
    return this.request<Monitor>(this.monitorsUrl, 'POST', monitor);
  }

  updateMonitor(id: number, monitor: Omit<Monitor, 'id' | 'status'>): Promise<Monitor> {
    return this.request<Monitor>(`${this.monitorsUrl}/${id}`, 'PUT', monitor);
  }

  deleteMonitor(id: number): Promise<void> {
    return this.request<void>(`${this.monitorsUrl}/${id}`, 'DELETE');
  }

  runCheck(id: number): Promise<Observation> {
    return this.request<Observation>(`${this.monitorsUrl}/${id}/check`, 'POST');
  }

  history(id: number): Promise<Observation[]> {
    return this.request<Observation[]>(`${this.monitorsUrl}/${id}/history`);
  }

  private async request<T>(url: string, method = 'GET', body?: object): Promise<T> {
    const response = await fetch(url, {
      method,
      credentials: 'same-origin',
      cache: 'no-store',
      headers: body ? { 'Content-Type': 'application/json' } : {},
      body: body ? JSON.stringify(body) : undefined
    });
    const data = response.status === 204 ? null : await response.json();
    if (!response.ok) {
      throw new ApiError(
        response.status,
        typeof data?.detail === 'string' ? data.detail : 'Request failed.'
      );
    }
    return data as T;
  }
}
