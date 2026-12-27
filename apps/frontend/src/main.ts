import { Component } from '@angular/core';
import { DatePipe, DecimalPipe } from '@angular/common';
import { FormsModule } from '@angular/forms';
import { bootstrapApplication } from '@angular/platform-browser';
import {
  ApiError,
  Incident,
  Monitor,
  NotificationDelivery,
  Observation,
  WatchTowerApi,
} from './api';

const targets = ['healthy', 'unavailable', 'slow', 'unknown']
  .map(path => 'http://127.0.0.1:8000/' + path)
  .concat('tcp://127.0.0.1:8000');

type AuthState = 'checking' | 'signed-out' | 'signed-in';

@Component({
  selector: 'wt-app',
  imports: [FormsModule, DatePipe, DecimalPipe],
  templateUrl: './dashboard.html'
})
class Dashboard {
  private readonly api = new WatchTowerApi();
  readonly targets = targets;
  authState: AuthState = 'checking';
  username = '';
  loginUsername = '';
  loginPassword = '';
  monitors: Monitor[] = [];
  editing?: Monitor;
  name = '';
  url = targets[0];
  failureThreshold = 3;
  selected?: Monitor;
  history: Observation[] = [];
  incidents: Incident[] = [];
  activeIncidentCount = 0;
  notifications: NotificationDelivery[] = [];
  telegramConfigured = false;
  busy = false;
  error = '';
  readonly pauseBusy = new Set<number>();
  private refreshTimer?: ReturnType<typeof setInterval>;

  constructor() {
    void this.initialize();
  }

  async initialize() {
    this.busy = true;
    try {
      const session = await this.api.currentSession();
      if (!session) {
        this.authState = 'signed-out';
        return;
      }
      this.username = session.username;
      this.authState = 'signed-in';
      this.monitors = await this.api.getMonitors();
      await this.refreshIncidents();
      await this.refreshNotifications();
      this.startMonitorRefresh();
    } catch (error) {
      if (this.authState === 'checking') {
        this.authState = 'signed-out';
        if (error instanceof ApiError && error.status === 404) {
          this.error = 'Authentication service is unavailable.';
          return;
        }
      }
      this.handleRequestError(error);
    } finally {
      this.busy = false;
    }
  }

  async login() {
    if (this.busy) return;
    this.busy = true;
    this.error = '';
    const password = this.loginPassword;
    this.loginPassword = '';

    try {
      const session = await this.api.login(this.loginUsername.trim(), password);
      this.username = session.username;
      this.authState = 'signed-in';
      this.loginUsername = '';
      this.startMonitorRefresh();
    } catch (error) {
      this.error = error instanceof ApiError && error.status === 401
        ? 'Invalid username or password.'
        : error instanceof ApiError && error.status === 404
          ? 'Authentication service is unavailable.'
          : this.errorMessage(error);
      this.busy = false;
      return;
    }

    try {
      this.monitors = await this.api.getMonitors();
      await this.refreshIncidents();
      await this.refreshNotifications();
    } catch (error) {
      this.handleRequestError(error);
    } finally {
      this.busy = false;
    }
  }

  logout() {
    this.perform(async () => {
      await this.api.logout();
      this.stopMonitorRefresh();
      this.api.clearSession();
      this.authState = 'signed-out';
      this.username = '';
      this.loginUsername = '';
      this.resetDashboard();
    });
  }

  async perform(action: () => Promise<void>) {
    if (this.busy) return;
    this.busy = true;
    this.error = '';
    try {
      await action();
    } catch (error) {
      this.handleRequestError(error);
    } finally {
      this.busy = false;
    }
  }

  edit(m?: Monitor) {
    this.editing = m;
    this.name = m?.name ?? '';
    this.url = m?.url ?? targets[0];
    this.failureThreshold = m?.failure_threshold ?? 3;
  }

  save() {
    const m = this.editing;
    this.perform(async () => {
      const monitor = {
        name: this.name.trim(),
        url: this.url,
        interval_seconds: m?.interval_seconds ?? 60,
        enabled: m?.enabled ?? true,
        failure_threshold: this.failureThreshold
      };
      if (m) await this.api.updateMonitor(m.id, monitor);
      else await this.api.createMonitor(monitor);
      this.edit();
      this.selected = undefined;
      this.monitors = await this.api.getMonitors();
    });
  }

  setPaused(m: Monitor, paused: boolean) {
    if (this.pauseBusy.has(m.id)) return;
    this.pauseBusy.add(m.id);
    this.perform(async () => {
      const updated = await this.api.updateMonitor(m.id, {
        name: m.name,
        url: m.url,
        interval_seconds: m.interval_seconds,
        enabled: !paused,
        failure_threshold: m.failure_threshold,
      });
      this.monitors = this.monitors.map(item => item.id === m.id ? updated : item);
    }).finally(() => this.pauseBusy.delete(m.id));
  }

  remove(m: Monitor) {
    if (!confirm('Delete ' + m.name + ' and its check history?')) return;
    this.perform(async () => {
      await this.api.deleteMonitor(m.id);
      if (this.editing?.id === m.id) this.edit();
      if (this.selected?.id === m.id) this.selected = undefined;
      this.monitors = this.monitors.filter(item => item.id !== m.id);
    });
  }

  show(m: Monitor, run = false) {
    this.perform(async () => {
      if (run) {
        await this.api.runCheck(m.id);
        this.monitors = await this.api.getMonitors();
      }
      this.history = await this.api.history(m.id);
      this.selected = m;
    });
  }

  private startMonitorRefresh() {
    this.stopMonitorRefresh();
    this.refreshTimer = setInterval(() => {
      if (this.authState !== 'signed-in') return;
      void this.api.getMonitors()
        .then(monitors => { this.monitors = monitors; })
        .catch(error => {
          if (error instanceof ApiError && error.status === 401) {
            this.handleRequestError(error);
          }
        });
      void this.refreshIncidents();
      void this.refreshNotifications();
    }, 5000);
  }

  sendTestNotification() {
    this.perform(async () => {
      await this.api.sendTestNotification();
      await this.refreshNotifications();
    });
  }

  private async refreshIncidents() {
    try {
      const summary = await this.api.incidents();
      this.activeIncidentCount = summary.active_count;
      this.incidents = summary.incidents;
    } catch (error) {
      if (error instanceof ApiError && error.status === 401) {
        this.handleRequestError(error);
      }
    }
  }

  private async refreshNotifications() {
    try {
      const summary = await this.api.notificationHistory();
      this.telegramConfigured = summary.configured;
      this.notifications = summary.notifications;
    } catch (error) {
      if (error instanceof ApiError && error.status === 401) {
        this.handleRequestError(error);
      }
    }
  }

  private stopMonitorRefresh() {
    if (this.refreshTimer) {
      clearInterval(this.refreshTimer);
      this.refreshTimer = undefined;
    }
  }

  isStale(m: Monitor): boolean {
    if (!m.enabled || m.paused_at || !m.next_due_at) return false;
    return Date.parse(m.next_due_at) < Date.now();
  }

  private handleRequestError(error: unknown) {
    if (error instanceof ApiError && error.status === 401) {
      this.stopMonitorRefresh();
      this.authState = 'signed-out';
      this.api.clearSession();
      this.username = '';
      this.loginPassword = '';
      this.resetDashboard();
      this.error = 'Session expired. Please sign in again.';
      return;
    }
    this.error = this.errorMessage(error);
  }

  private errorMessage(error: unknown): string {
    return error instanceof Error ? error.message : 'Request failed.';
  }

  private resetDashboard() {
    this.monitors = [];
    this.edit();
    this.selected = undefined;
    this.history = [];
  }
}

bootstrapApplication(Dashboard);
