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
<<<<<<< HEAD

  async currentSession(): Promise<string | null> {
    try {
      const data = await this.request<{ username?: unknown }>(`${this.authUrl}/session`);
      if (typeof data.username !== 'string' || !data.username) {
        throw new Error('Invalid authentication response.');
      }
      return data.username;
    } catch (error) {
      if (error instanceof ApiError && error.status === 401) return null;
=======
  private csrfToken: string | null = null;

  async currentSession(): Promise<{ username: string; csrfToken: string } | null> {
    try {
      const data = await this.request<{ username: string; csrf_token: string }>(
        `${this.authUrl}/session`
      );
      this.csrfToken = data.csrf_token;
      return { username: data.username, csrfToken: data.csrf_token };
    } catch (error) {
      if (error instanceof ApiError && error.status === 401) {
        this.csrfToken = null;
        return null;
      }
>>>>>>> origin/main
      throw error;
    }
  }

<<<<<<< HEAD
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
=======
  async login(username: string, password: string): Promise<{ username: string; csrfToken: string }> {
    const data = await this.request<{ username: string; csrf_token: string }>(
      `${this.authUrl}/login`,
      'POST',
      { username, password },
      false
    );
    this.csrfToken = data.csrf_token;
    return { username: data.username, csrfToken: data.csrf_token };
  }

  async logout(): Promise<void> {
    await this.request<void>(`${this.authUrl}/logout`, 'POST', undefined, true);
    this.csrfToken = null;
>>>>>>> origin/main
  }

  getMonitors(): Promise<Monitor[]> {
    return this.request<Monitor[]>(this.monitorsUrl);
  }

  createMonitor(monitor: Omit<Monitor, 'id' | 'status'>): Promise<Monitor> {
<<<<<<< HEAD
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
=======
    return this.request<Monitor>(this.monitorsUrl, 'POST', monitor, true);
  }

  updateMonitor(id: number, monitor: Omit<Monitor, 'id' | 'status'>): Promise<Monitor> {
    return this.request<Monitor>(`${this.monitorsUrl}/${id}`, 'PUT', monitor, true);
  }

  deleteMonitor(id: number): Promise<void> {
    return this.request<void>(`${this.monitorsUrl}/${id}`, 'DELETE', undefined, true);
  }

  runCheck(id: number): Promise<Observation> {
    return this.request<Observation>(`${this.monitorsUrl}/${id}/check`, 'POST', undefined, true);
>>>>>>> origin/main
  }

  history(id: number): Promise<Observation[]> {
    return this.request<Observation[]>(`${this.monitorsUrl}/${id}/history`);
  }

<<<<<<< HEAD
  private async request<T>(url: string, method = 'GET', body?: object): Promise<T> {
=======
  clearSession(): void {
    this.csrfToken = null;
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

>>>>>>> origin/main
    const response = await fetch(url, {
      method,
      credentials: 'same-origin',
      cache: 'no-store',
<<<<<<< HEAD
      headers: body ? { 'Content-Type': 'application/json' } : {},
      body: body ? JSON.stringify(body) : undefined
    });
=======
      headers,
      body: body ? JSON.stringify(body) : undefined,
    });

>>>>>>> origin/main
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
