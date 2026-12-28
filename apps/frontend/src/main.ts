import { Component, inject, OnDestroy } from '@angular/core';
import { DatePipe, DecimalPipe } from '@angular/common';
import { FormsModule } from '@angular/forms';
import { bootstrapApplication } from '@angular/platform-browser';
import { provideRouter, RouterOutlet } from '@angular/router';
import {
  ApiError,
  Incident,
  Monitor,
  NotificationDelivery,
  Observation,
  WatchTowerApi,
} from './api';
import { AuthService, requireSession } from './auth';
import { LoginPage } from './login';

@Component({
  selector: 'wt-dashboard',
  imports: [FormsModule, DatePipe, DecimalPipe],
  templateUrl: './dashboard.html'
})
class Dashboard implements OnDestroy {
  private readonly api = inject(WatchTowerApi);
  protected readonly auth = inject(AuthService);
  monitors: Monitor[] = [];
  editing?: Monitor;
  name = '';
  url = '';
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
  private destroyed = false;

  constructor() {
    void this.initialize();
  }

  ngOnDestroy(): void {
    this.destroyed = true;
    clearInterval(this.refreshTimer);
  }

  private async initialize() {
    this.busy = true;
    try {
      this.monitors = await this.api.getMonitors();
      await this.refreshIncidents();
      await this.refreshNotifications();
    } catch (error) {
      this.handleRequestError(error);
    } finally {
      this.busy = false;
      if (!this.destroyed && this.auth.username()) {
        this.startMonitorRefresh();
      }
    }
  }

  logout() {
    this.perform(() => this.auth.logout());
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
    this.url = m?.url ?? '';
    this.failureThreshold = m?.failure_threshold ?? 3;
  }

  save() {
    const m = this.editing;
    this.perform(async () => {
      const monitor = {
        name: this.name.trim(),
        url: this.url.trim(),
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
    this.refreshTimer = setInterval(() => {
      if (!this.auth.username()) return;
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

  isStale(m: Monitor): boolean {
    if (!m.enabled || m.paused_at || !m.next_due_at) return false;
    return Date.parse(m.next_due_at) < Date.now();
  }

  private handleRequestError(error: unknown) {
    if (this.destroyed) return;
    if (error instanceof ApiError && error.status === 401) {
      this.auth.expireSession();
      return;
    }
    this.error = error instanceof Error ? error.message : 'Request failed.';
  }
}

@Component({
  selector: 'wt-app',
  imports: [RouterOutlet],
  template: '<router-outlet />',
})
class App {}

bootstrapApplication(App, {
  providers: [
    provideRouter([
      { path: '', pathMatch: 'full', component: Dashboard, canActivate: [requireSession] },
      { path: 'login', component: LoginPage },
      { path: '**', redirectTo: '' },
    ]),
  ],
});
