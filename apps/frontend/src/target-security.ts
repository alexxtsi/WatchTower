import { Component, inject } from '@angular/core';
import { DatePipe } from '@angular/common';
import { FormsModule } from '@angular/forms';
import { RouterLink } from '@angular/router';
import { Approval, ApprovalConfig, WatchTowerApi } from './api';
import { AuthService } from './auth';
import { errorMessage, isUnauthorized } from './ui';

@Component({
  selector: 'wt-target-security',
  imports: [DatePipe, FormsModule, RouterLink],
  templateUrl: './target-security.html',
})
export class TargetSecurityPage {
  private api = inject(WatchTowerApi);
  private auth = inject(AuthService);
  approvals?: Approval[];
  draft?: ApprovalConfig;
  selected?: Approval;
  busy = false;
  error = '';

  constructor() { void this.refresh(); }

  async refresh(action?: () => Promise<unknown>, review?: {action: string; row: Approval}) {
    if (this.busy) return;
    this.busy = true;
    this.error = '';
    try {
      if (review) {
        const monitors = await this.api.associatedMonitors(review.row.id);
        const names = monitors.map(m => m.name).join(', ') || 'None';
        if (!window.confirm(`${review.action} for ${review.row.host}:${review.row.port}?\nAssociated monitors: ${names}.\nMonitor history will be kept.`)) return;
      }
      if (action) {
        await action();
        this.draft = undefined;
        this.selected = undefined;
      }
      this.approvals = await this.api.approvals();
    } catch (error) {
      if (isUnauthorized(error)) this.auth.expireSession();
      else this.error = errorMessage(error);
    } finally { this.busy = false; }
  }

  edit(row?: Approval) {
    this.selected = row;
    this.draft = {host: row?.host ?? '', protocol: row?.protocol ?? 'https', port: row?.port ?? 443,
      description: row?.description ?? '', enabled: row?.enabled ?? true};
  }

  save(draft: ApprovalConfig) {
    const row = this.selected;
    const replacesOrigin = row && (draft.host !== row.host || draft.protocol !== row.protocol || draft.port !== row.port);
    void this.refresh(() => this.api.saveApproval(draft, row?.id),
      replacesOrigin ? {action: 'Replace this approved origin', row} : undefined);
  }

  toggle(row: Approval) {
    void this.refresh(() => this.api.setApprovalEnabled(row.id, !row.enabled),
      row.enabled ? {action: 'Disable this approval', row} : undefined);
  }

  remove(row: Approval) {
    void this.refresh(() => this.api.removeApproval(row.id), {action: 'Delete this approval', row});
  }
}
