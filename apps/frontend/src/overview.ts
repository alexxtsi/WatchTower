import { DatePipe } from '@angular/common';
import { Component, inject, OnDestroy } from '@angular/core';
import { RouterLink } from '@angular/router';
import { ApiError, Incident, WatchTowerApi } from './api';
import { AuthService } from './auth';
import {
  checkResult, errorMessage, incidentDuration, isUnauthorized,
  monitorStatus, overviewSample, statusLabel,
} from './ui';

@Component({
  selector: 'wt-overview',
  imports: [DatePipe, RouterLink],
  templateUrl: './overview.html',
})
export class OverviewPage implements OnDestroy {
  private readonly api = inject(WatchTowerApi);
  private readonly auth = inject(AuthService);
  loading = true;
  error = '';
  activeIncidents: Incident[] = [];
  sample = overviewSample([]);
  lastComplete?: Date;
  hasSnapshot = false;
  activeIncidentCount = 0;
  stats = { total: 0, up: 0, down: 0, paused: 0, pending: 0, blocked: 0 };
  private loadVersion = 0;
  private timer?: ReturnType<typeof setInterval>;
  private destroyed = false;

  constructor() {
    void this.load();
    this.timer = setInterval(() => {
      if (!this.destroyed && !this.loading) void this.load(false);
    }, 10000);
  }

  ngOnDestroy(): void {
    this.destroyed = true;
    clearInterval(this.timer);
  }

  async load(showLoading = true): Promise<void> {
    const version = ++this.loadVersion;
    if (showLoading) this.loading = true;
    this.error = '';
    try {
      const [monitors, incidentSummary] = await Promise.all([
        this.api.getMonitors(),
        this.api.incidents(),
      ]);
      const histories = await Promise.all(monitors.map(async monitor => {
        try {
          return { monitor, history: await this.api.history(monitor.id, 20) };
        } catch (error) {
          if (isUnauthorized(error)) throw error;
          return { monitor, history: null };
        }
      }));
      if (version !== this.loadVersion || this.destroyed) return;

      const counts = { total: monitors.length, up: 0, down: 0, paused: 0, pending: 0, blocked: 0 };
      for (const monitor of monitors) {
        counts[monitorStatus(monitor)]++;
      }
      this.stats = counts;
      this.activeIncidentCount = incidentSummary.active_count;
      this.activeIncidents = incidentSummary.incidents
        .filter(incident => incident.status === 'active')
        .slice(0, 5);

      this.sample = overviewSample(histories);
      this.hasSnapshot = true;
      if (!this.sample.unavailable) this.lastComplete = new Date();
    } catch (error) {
      if (version !== this.loadVersion || this.destroyed) return;
      if (isUnauthorized(error)) {
        this.auth.expireSession();
        return;
      }
      this.error = error instanceof ApiError ? error.message : errorMessage(error);
    } finally {
      if (version === this.loadVersion) this.loading = false;
    }
  }

  protected readonly statusLabel = statusLabel;
  protected readonly checkResult = checkResult;
  protected readonly incidentDuration = incidentDuration;
}
