import { DatePipe } from '@angular/common';
import { Component, inject, OnDestroy } from '@angular/core';
import { RouterLink } from '@angular/router';
import { ApiError, NotificationDelivery, WatchTowerApi } from './api';
import { AuthService } from './auth';
import { errorMessage, eventLabel, isUnauthorized, statusLabel } from './ui';

@Component({
  selector: 'wt-notifications',
  imports: [DatePipe, RouterLink],
  templateUrl: './notifications.html',
})
export class NotificationsPage implements OnDestroy {
  private readonly api = inject(WatchTowerApi);
  private readonly auth = inject(AuthService);
  configured = false;
  deliveries: NotificationDelivery[] = [];
  loading = true;
  testing = false;
  error = '';
  success = '';
  private loadVersion = 0;
  private timer?: ReturnType<typeof setInterval>;
  private destroyed = false;

  constructor() {
    void this.load();
    this.timer = setInterval(() => {
      if (!this.destroyed && !this.loading && !this.testing) void this.load(false);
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
      const summary = await this.api.notificationHistory();
      if (version !== this.loadVersion || this.destroyed) return;
      this.configured = summary.configured;
      this.deliveries = summary.notifications;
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

  async sendTest(): Promise<void> {
    if (this.testing || !this.configured) return;
    this.testing = true;
    this.error = '';
    this.success = '';
    try {
      await this.api.sendTestNotification();
      this.success = 'Test notification queued for delivery.';
      await this.load(false);
    } catch (error) {
      if (isUnauthorized(error)) {
        this.auth.expireSession();
        return;
      }
      this.error = error instanceof ApiError ? error.message : errorMessage(error, 'Unable to send test notification.');
    } finally {
      this.testing = false;
    }
  }

  protected readonly statusLabel = statusLabel;
  protected readonly eventLabel = eventLabel;
}
