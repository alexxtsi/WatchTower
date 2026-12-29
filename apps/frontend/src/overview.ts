import { DatePipe } from '@angular/common';
import { Component, inject, OnDestroy } from '@angular/core';
import { RouterLink } from '@angular/router';
import { ApiError, Incident, Monitor, Observation, WatchTowerApi } from './api';
import { AuthService } from './auth';
import {
  averageMs, checkResult, errorMessage, incidentDuration, isUnauthorized,
  monitorStatus, percent, statusLabel,
} from './ui';

interface ActivityItem {
  monitorId: number;
  monitorName: string;
  observation: Observation;
}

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
  monitors: Monitor[] = [];
  activeIncidents: Incident[] = [];
  recentActivity: ActivityItem[] = [];
  activeIncidentCount = 0;
  availability = '—';
  averageResponse = '—';
  sampledChecks = 0;
  stats = { total: 0, up: 0, down: 0, paused: 0, pending: 0 };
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
          return { monitor, history: [] as Observation[] };
        }
      }));
      if (version !== this.loadVersion || this.destroyed) return;

      this.monitors = monitors;
      const counts = { total: monitors.length, up: 0, down: 0, paused: 0, pending: 0 };
      for (const monitor of monitors) {
        counts[monitorStatus(monitor)]++;
      }
      this.stats = counts;
      this.activeIncidentCount = incidentSummary.active_count;
      this.activeIncidents = incidentSummary.incidents
        .filter(incident => incident.status === 'active')
        .slice(0, 5);

      const activity = histories.flatMap(({ monitor, history }) =>
        history.map(observation => ({
          monitorId: monitor.id,
          monitorName: monitor.name,
          observation,
        })),
      );
      activity.sort((a, b) => Date.parse(b.observation.checked_at) - Date.parse(a.observation.checked_at));
      this.recentActivity = activity.slice(0, 8);
      this.sampledChecks = activity.length;
      const healthy = activity.filter(item => item.observation.healthy).length;
      this.availability = percent(healthy, activity.length);
      this.averageResponse = averageMs(activity.map(item => item.observation.elapsed_ms));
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
