import { DatePipe } from '@angular/common';
import { Component, inject, OnDestroy } from '@angular/core';
import { ActivatedRoute, Router, RouterLink } from '@angular/router';
import { ApiError, Incident, Monitor, Observation, WatchTowerApi } from './api';
import { AuthService } from './auth';
import { ConfirmDialogComponent } from './confirm-dialog';
import { MonitorFormComponent } from './monitor-form';
import {
  averageMs, checkFailure, checkResult, errorMessage, incidentDuration,
  isStale, isUnauthorized, monitorStatus, monitorType, percent, statusLabel,
} from './ui';

@Component({
  selector: 'wt-monitor-details',
  imports: [DatePipe, RouterLink, MonitorFormComponent, ConfirmDialogComponent],
  templateUrl: './monitor-details.html',
})
export class MonitorDetailsPage implements OnDestroy {
  private readonly api = inject(WatchTowerApi);
  private readonly auth = inject(AuthService);
  private readonly route = inject(ActivatedRoute);
  private readonly router = inject(Router);
  private readonly id = Number(this.route.snapshot.paramMap.get('id'));

  monitor?: Monitor;
  history: Observation[] = [];
  incidents: Incident[] = [];
  loading = true;
  error = '';
  success = '';
  actionBusy = false;
  formOpen = false;
  deleteOpen = false;
  deleteBusy = false;
  private loadVersion = 0;
  private timer?: ReturnType<typeof setInterval>;
  private destroyed = false;

  constructor() {
    void this.load();
  }

  ngOnDestroy(): void {
    this.destroyed = true;
    clearInterval(this.timer);
  }

  get availability(): string {
    return percent(this.history.filter(item => item.healthy).length, this.history.length);
  }

  get averageResponse(): string {
    return averageMs(this.history.map(item => item.elapsed_ms));
  }

  get latest(): Observation | undefined {
    return this.history[0];
  }

  async load(showLoading = true): Promise<void> {
    const version = ++this.loadVersion;
    if (!Number.isInteger(this.id) || this.id <= 0) {
      this.loading = false;
      this.error = 'Monitor not found.';
      return;
    }
    if (showLoading) this.loading = true;
    this.error = '';
    try {
      const [monitor, history, summary] = await Promise.all([
        this.api.getMonitor(this.id),
        this.api.history(this.id, 50),
        this.api.incidents(),
      ]);
      if (version !== this.loadVersion || this.destroyed) return;
      this.monitor = monitor;
      this.history = history;
      this.incidents = summary.incidents.filter(incident => incident.monitor_id === monitor.id);
      if (!this.timer) {
        this.timer = setInterval(() => {
          if (!this.destroyed && !this.formOpen && !this.deleteOpen) void this.load(false);
        }, 10000);
      }
    } catch (error) {
      if (version !== this.loadVersion || this.destroyed) return;
      if (isUnauthorized(error)) {
        this.auth.expireSession();
        return;
      }
      this.error = error instanceof ApiError && error.status === 404
        ? 'Monitor not found.'
        : error instanceof ApiError ? error.message : errorMessage(error);
    } finally {
      if (version === this.loadVersion) this.loading = false;
    }
  }

  async togglePaused(): Promise<void> {
    const monitor = this.monitor;
    if (!monitor || this.actionBusy) return;
    this.actionBusy = true;
    this.error = '';
    this.success = '';
    try {
      const updated = await this.api.setEnabled(monitor.id, !monitor.enabled);
      this.monitor = updated;
      this.success = updated.enabled ? 'Monitor resumed.' : 'Monitor paused.';
    } catch (error) {
      this.handleActionError(error);
    } finally {
      this.actionBusy = false;
    }
  }

  async runCheck(): Promise<void> {
    const monitor = this.monitor;
    if (!monitor || this.actionBusy) return;
    this.actionBusy = true;
    this.error = '';
    this.success = '';
    try {
      const result = await this.api.runCheck(monitor.id);
      this.success = `Manual check completed: ${result.healthy ? 'UP' : 'DOWN'}.`;
      await this.load(false);
    } catch (error) {
      this.handleActionError(error);
    } finally {
      this.actionBusy = false;
    }
  }

  onSaved(monitor: Monitor): void {
    this.formOpen = false;
    this.monitor = monitor;
    this.success = 'Monitor updated.';
    void this.load(false);
  }

  async confirmDelete(): Promise<void> {
    const monitor = this.monitor;
    if (!monitor || this.deleteBusy) return;
    this.deleteBusy = true;
    try {
      await this.api.deleteMonitor(monitor.id);
      await this.router.navigateByUrl('/monitors');
    } catch (error) {
      this.deleteOpen = false;
      this.handleActionError(error);
    } finally {
      this.deleteBusy = false;
    }
  }

  private handleActionError(error: unknown): void {
    if (isUnauthorized(error)) {
      this.auth.expireSession();
      return;
    }
    this.error = error instanceof ApiError ? error.message : errorMessage(error, 'Request failed.');
  }

  protected readonly statusLabel = statusLabel;
  protected readonly monitorStatus = monitorStatus;
  protected readonly monitorType = monitorType;
  protected readonly isStale = isStale;
  protected readonly checkResult = checkResult;
  protected readonly checkFailure = checkFailure;
  protected readonly incidentDuration = incidentDuration;
}
