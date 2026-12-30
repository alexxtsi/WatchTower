import { Component, EventEmitter, HostListener, inject, Input, OnDestroy, OnInit, Output } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { ApiError, Monitor, WatchTowerApi } from './api';
import { AuthService } from './auth';
import { formError, monitorForm } from './monitor-config';
import { errorMessage, isUnauthorized } from './ui';

@Component({
  selector: 'wt-monitor-form',
  imports: [FormsModule],
  template: `
    <div class="modal-backdrop" (click)="close()">
      <div class="modal" role="dialog" aria-modal="true" aria-labelledby="monitor-form-title" (click)="$event.stopPropagation()">
        <div class="modal-header">
          <div>
            <h2 id="monitor-form-title">{{ monitor ? 'Edit monitor' : 'Add monitor' }}</h2>
            <small>{{ monitor ? 'Update the monitor configuration.' : 'Create a new HTTP or HTTPS monitor.' }}</small>
          </div>
          <button class="icon-btn" type="button" aria-label="Close dialog" [disabled]="busy" (click)="close()">×</button>
        </div>
        <form #form="ngForm" novalidate (ngSubmit)="save()">
          <div class="modal-body">
            @if (error) { <p class="alert alert-error" role="alert">{{ error }}</p> }
            <fieldset class="form-section">
              <legend>Basic configuration</legend>
              <div class="form-grid">
                <div class="field span-2">
                  <label for="monitor-name">Name</label>
                  <input id="monitor-name" name="name" [(ngModel)]="draft.name" maxlength="100" required
                         [disabled]="busy" autocomplete="off">
                </div>
                <div class="field span-2">
                  <label for="monitor-url">Target URL</label>
                  <input id="monitor-url" name="url" type="url" [(ngModel)]="draft.url" maxlength="2083" required
                         [disabled]="busy" spellcheck="false" aria-describedby="target-hint">
                  <p id="target-hint" class="field-hint">Public HTTP(S) targets are checked automatically. Private targets need an exact approval.
                    Loopback, metadata, link-local and other special-purpose destinations cannot be approved.
                    <a href="/settings/target-security" target="_blank" rel="noopener">Open Target Security in a new tab</a> to keep your draft.</p>
                </div>
                <div class="field">
                  <span class="field-label">Monitor type</span>
                  <div class="readonly-value">{{ typeLabel() }}</div>
                  <p class="field-hint">{{ isTcp ? 'Existing TCP monitor (legacy).' : 'HTTP and HTTPS targets are supported.' }}</p>
                </div>
                <div class="field">
                  <label for="monitor-interval">Check interval (seconds)</label>
                  <input id="monitor-interval" name="interval" type="number" min="10" max="3600" required
                         [(ngModel)]="draft.interval_seconds" [disabled]="busy">
                  <p class="field-hint">10–3600 seconds.</p>
                </div>
              </div>
            </fieldset>
            <button class="advanced-toggle" type="button" [attr.aria-expanded]="advancedOpen"
                    (click)="advancedOpen = !advancedOpen">
              {{ advancedOpen ? 'Hide advanced settings' : 'Show advanced settings' }}
            </button>
            @if (advancedOpen) {
              <fieldset class="form-section advanced-fields">
                <legend>Advanced configuration</legend>
                <div class="form-grid">
                  @if (!isTcp) {
                    <div class="field">
                      <label for="monitor-method">HTTP method</label>
                      <select id="monitor-method" name="method" [(ngModel)]="draft.method" [disabled]="busy">
                        <option value="GET">GET</option>
                        <option value="HEAD">HEAD</option>
                      </select>
                    </div>
                    <div class="field">
                      <label for="monitor-expected">Expected HTTP status</label>
                      <input id="monitor-expected" name="expected" type="number" min="100" max="599"
                             placeholder="Any 2xx" [(ngModel)]="draft.expected_status_code" [disabled]="busy">
                      <p class="field-hint">Leave blank to accept any 2xx response.</p>
                    </div>
                  }
                  <div class="field">
                    <label for="monitor-timeout">Timeout (seconds)</label>
                    <input id="monitor-timeout" name="timeout" type="number" min="1" max="30" required
                           [(ngModel)]="draft.timeout_seconds" [disabled]="busy">
                    <p class="field-hint">1–30 seconds.</p>
                  </div>
                  <div class="field">
                    <label for="monitor-threshold">Failure threshold</label>
                    <input id="monitor-threshold" name="threshold" type="number" min="1" max="100" required
                           [(ngModel)]="draft.failure_threshold" [disabled]="busy">
                    <p class="field-hint">Consecutive failures before an incident opens.</p>
                  </div>
                  <div class="field">
                    <label for="monitor-enabled">Monitoring state</label>
                    <select id="monitor-enabled" name="enabled" [(ngModel)]="draft.enabled" [disabled]="busy">
                      <option [ngValue]="true">Enabled</option>
                      <option [ngValue]="false">Paused</option>
                    </select>
                  </div>
                  <div class="field span-2">
                    <label for="monitor-description">Description</label>
                    <textarea id="monitor-description" name="description" maxlength="1000"
                              [(ngModel)]="draft.description" [disabled]="busy"></textarea>
                  </div>
                </div>
              </fieldset>
            }
          </div>
          <div class="modal-footer">
            <button class="btn btn-secondary" type="button" [disabled]="busy" (click)="close()">Cancel</button>
            <button class="btn btn-primary" type="submit" [disabled]="busy">
              {{ busy ? 'Saving…' : monitor ? 'Save changes' : 'Create monitor' }}
            </button>
          </div>
        </form>
      </div>
    </div>
  `,
})
export class MonitorFormComponent implements OnInit, OnDestroy {
  private readonly api = inject(WatchTowerApi);
  private readonly auth = inject(AuthService);
  @Input() monitor?: Monitor;
  @Output() saved = new EventEmitter<Monitor>();
  @Output() closed = new EventEmitter<void>();

  draft = monitorForm();
  advancedOpen = false;
  busy = false;
  error = '';

  ngOnInit(): void {
    this.draft = monitorForm(this.monitor);
    this.advancedOpen = !!this.monitor;
    document.body.classList.add('modal-open');
  }

  ngOnDestroy(): void {
    document.body.classList.remove('modal-open');
  }

  get isTcp(): boolean {
    return this.draft.url.trim().toLowerCase().startsWith('tcp://');
  }

  typeLabel(): string {
    return this.isTcp ? 'TCP (legacy)' : 'HTTP / HTTPS';
  }

  close(): void {
    if (!this.busy) this.closed.emit();
  }

  @HostListener('document:keydown.escape')
  onEscape(): void {
    this.close();
  }

  async save(): Promise<void> {
    if (this.busy) return;
    const payload = { ...this.draft, name: this.draft.name.trim(), url: this.draft.url.trim() };
    const problem = formError(payload, this.monitor?.url);
    if (problem) {
      this.error = problem;
      return;
    }
    this.busy = true;
    this.error = '';
    try {
      const result = this.monitor
        ? await this.api.updateMonitor(this.monitor.id, payload)
        : await this.api.createMonitor(payload);
      this.saved.emit(result);
    } catch (error) {
      if (isUnauthorized(error)) {
        this.auth.expireSession();
      } else {
        this.error = error instanceof ApiError ? error.message : errorMessage(error, 'Unable to save monitor.');
      }
    } finally {
      this.busy = false;
    }
  }
}
