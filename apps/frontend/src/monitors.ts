import { DatePipe } from '@angular/common';
import { Component, HostListener, inject, OnDestroy } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { RouterLink } from '@angular/router';
import { ApiError, Monitor, WatchTowerApi } from './api';
import { AuthService } from './auth';
import { ConfirmDialogComponent } from './confirm-dialog';
import { matchesMonitor } from './monitor-config';
import { MonitorFormComponent } from './monitor-form';
import { errorMessage, isUnauthorized, monitorStatus, statusLabel } from './ui';

@Component({
  selector: 'wt-monitors',
  imports: [DatePipe, FormsModule, RouterLink, MonitorFormComponent, ConfirmDialogComponent],
  templateUrl: './monitors.html',
})
export class MonitorsPage implements OnDestroy {
  private readonly api = inject(WatchTowerApi);
  private readonly auth = inject(AuthService);
  monitors: Monitor[] = [];
  loading = true;
  error = '';
  success = '';
  search = '';
  statusFilter = '';
  menuOpenId: number | null = null;
  formOpen = false;
  editing?: Monitor;
  deleteTarget?: Monitor;
  deleteBusy = false;
  readonly busyIds = new Set<number>();
  private loadVersion = 0;
  private timer?: ReturnType<typeof setInterval>;
  private destroyed = false;

  constructor() {
    void this.load();
    this.timer = setInterval(() => {
      if (!this.destroyed && !this.formOpen && !this.deleteTarget) void this.load(false);
    }, 5000);
  }

  ngOnDestroy(): void {
    this.destroyed = true;
    clearInterval(this.timer);
    document.body.classList.remove('modal-open');
  }

  get visibleMonitors(): Monitor[] {
    return this.monitors.filter(monitor => matchesMonitor(monitor, this.search, this.statusFilter));
  }

  async load(showLoading = true): Promise<void> {
    const version = ++this.loadVersion;
    if (showLoading) this.loading = true;
    this.error = '';
    try {
      const monitors = await this.api.getMonitors();
      if (version === this.loadVersion && !this.destroyed) this.monitors = monitors;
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

  openCreate(): void {
    this.editing = undefined;
    this.formOpen = true;
    this.error = '';
    this.success = '';
    this.menuOpenId = null;
  }

  openEdit(monitor: Monitor): void {
    this.editing = monitor;
    this.formOpen = true;
    this.error = '';
    this.success = '';
    this.menuOpenId = null;
  }

  closeForm(): void {
    this.formOpen = false;
    this.editing = undefined;
  }

  onSaved(monitor: Monitor): void {
    const editing = !!this.editing;
    this.closeForm();
    this.success = editing ? `Monitor "${monitor.name}" updated.` : `Monitor "${monitor.name}" created.`;
    void this.load(false);
  }

  toggleMenu(id: number, event: Event): void {
    event.stopPropagation();
    this.menuOpenId = this.menuOpenId === id ? null : id;
  }

  @HostListener('document:click')
  closeMenu(): void {
    this.menuOpenId = null;
  }

  @HostListener('document:keydown.escape')
  closeMenuOnEscape(): void {
    this.menuOpenId = null;
  }

  async togglePaused(monitor: Monitor): Promise<void> {
    if (this.busyIds.has(monitor.id)) return;
    this.busyIds.add(monitor.id);
    this.error = '';
    this.success = '';
    this.menuOpenId = null;
    try {
      const updated = await this.api.setEnabled(monitor.id, !monitor.enabled);
      this.monitors = this.monitors.map(item => item.id === updated.id ? updated : item);
      this.success = updated.enabled ? `Monitor "${monitor.name}" resumed.` : `Monitor "${monitor.name}" paused.`;
    } catch (error) {
      this.handleActionError(error);
    } finally {
      this.busyIds.delete(monitor.id);
    }
  }

  async runCheck(monitor: Monitor): Promise<void> {
    if (this.busyIds.has(monitor.id)) return;
    this.busyIds.add(monitor.id);
    this.error = '';
    this.success = '';
    this.menuOpenId = null;
    try {
      const result = await this.api.runCheck(monitor.id);
      this.success = `Manual check for "${monitor.name}" completed: ${result.healthy ? 'UP' : 'DOWN'}.`;
      await this.load(false);
    } catch (error) {
      this.handleActionError(error);
    } finally {
      this.busyIds.delete(monitor.id);
    }
  }

  askDelete(monitor: Monitor): void {
    this.deleteTarget = monitor;
    this.menuOpenId = null;
  }

  cancelDelete(): void {
    if (!this.deleteBusy) this.deleteTarget = undefined;
  }

  async confirmDelete(): Promise<void> {
    const target = this.deleteTarget;
    if (!target || this.deleteBusy) return;
    this.deleteBusy = true;
    this.error = '';
    this.success = '';
    try {
      await this.api.deleteMonitor(target.id);
      this.monitors = this.monitors.filter(item => item.id !== target.id);
      this.deleteTarget = undefined;
      this.success = `Monitor "${target.name}" deleted.`;
    } catch (error) {
      if (isUnauthorized(error)) {
        this.auth.expireSession();
      } else {
        this.handleActionError(error);
      }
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
}
