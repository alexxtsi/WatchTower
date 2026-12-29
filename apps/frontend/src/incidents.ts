import { DatePipe } from '@angular/common';
import { Component, inject, OnDestroy } from '@angular/core';
import { RouterLink } from '@angular/router';
import { ApiError, Incident, WatchTowerApi } from './api';
import { AuthService } from './auth';
import { checkFailure, errorMessage, incidentDuration, isUnauthorized, statusLabel } from './ui';

@Component({
  selector: 'wt-incidents',
  imports: [DatePipe, RouterLink],
  templateUrl: './incidents.html',
})
export class IncidentsPage implements OnDestroy {
  private readonly api = inject(WatchTowerApi);
  private readonly auth = inject(AuthService);
  incidents: Incident[] = [];
  activeCount = 0;
  filter: 'all' | 'active' | 'resolved' = 'all';
  loading = true;
  error = '';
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

  get visibleIncidents(): Incident[] {
    return this.filter === 'all' ? this.incidents : this.incidents.filter(item => item.status === this.filter);
  }

  async load(showLoading = true): Promise<void> {
    const version = ++this.loadVersion;
    if (showLoading) this.loading = true;
    this.error = '';
    try {
      const summary = await this.api.incidents();
      if (version !== this.loadVersion || this.destroyed) return;
      this.incidents = summary.incidents;
      this.activeCount = summary.active_count;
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
  protected readonly checkFailure = checkFailure;
  protected readonly incidentDuration = incidentDuration;
}
