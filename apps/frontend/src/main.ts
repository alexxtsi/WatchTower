import { Component } from '@angular/core';
import { DatePipe } from '@angular/common';
import { FormsModule } from '@angular/forms';
import { bootstrapApplication } from '@angular/platform-browser';

interface Monitor {
  id: number;
  name: string;
  url: string;
  interval_seconds: number;
  enabled: boolean;
  status: string;
}

interface Observation {
  execution_id: string;
  url: string;
  checked_at: string;
  healthy: boolean;
  status_code: number | null;
  elapsed_ms: number;
  error: string | null;
}

const targets = ['healthy', 'unavailable', 'slow', 'unknown']
  .map(path => 'http://127.0.0.1:8081/' + path)
  .concat('tcp://127.0.0.1:8081');

async function api<T>(path = '', method = 'GET', body?: object): Promise<T> {
  const response = await fetch('/api/v1/monitors' + path, {
    method,
    headers: body ? { 'Content-Type': 'application/json' } : {},
    body: JSON.stringify(body)
  });
  const data = response.status === 204 ? null : await response.json();
  if (!response.ok) throw new Error(typeof data.detail === 'string' ? data.detail : 'Check your monitor settings.');
  return data;
}

@Component({
  selector: 'wt-app',
  imports: [FormsModule, DatePipe],
  templateUrl: './dashboard.html'
})
class Dashboard {
  targets = targets;
  monitors: Monitor[] = [];
  editing?: Monitor;
  name = '';
  url = targets[0];
  selected?: Monitor;
  history: Observation[] = [];
  busy = false;
  error = '';

  constructor() {
    this.perform(async () => { this.monitors = await api<Monitor[]>(); });
  }

  async perform(action: () => Promise<void>) {
    if (this.busy) return;
    this.busy = true;
    this.error = '';
    try {
      await action();
    } catch (error) {
      this.error = error instanceof Error ? error.message : 'Request failed';
    } finally {
      this.busy = false;
    }
  }

  edit(m?: Monitor) {
    this.editing = m;
    this.name = m?.name ?? '';
    this.url = m?.url ?? targets[0];
  }

  save() {
    const m = this.editing;
    this.perform(async () => {
      await api(m ? '/' + m.id : '', m ? 'PUT' : 'POST', {
        name: this.name.trim(), url: this.url,
        interval_seconds: m?.interval_seconds ?? 60, enabled: m?.enabled ?? true
      });
      this.edit();
      this.selected = undefined;
      this.monitors = await api<Monitor[]>();
    });
  }

  remove(m: Monitor) {
    if (!confirm('Delete ' + m.name + ' and its check history?')) return;
    this.perform(async () => {
      await api('/' + m.id, 'DELETE');
      if (this.editing?.id === m.id) this.edit();
      if (this.selected?.id === m.id) this.selected = undefined;
      this.monitors = this.monitors.filter(item => item.id !== m.id);
    });
  }

  show(m: Monitor, run = false) {
    this.perform(async () => {
      if (run) {
        await api('/' + m.id + '/check', 'POST');
        this.monitors = await api<Monitor[]>();
      }
      this.history = await api<Observation[]>('/' + m.id + '/history');
      this.selected = m;
    });
  }
}

bootstrapApplication(Dashboard);
