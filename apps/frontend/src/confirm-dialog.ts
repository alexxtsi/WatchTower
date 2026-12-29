import { Component, EventEmitter, HostListener, Input, Output } from '@angular/core';

@Component({
  selector: 'wt-confirm-dialog',
  template: `
    <div class="modal-backdrop" (click)="cancel.emit()">
      <div class="modal modal-sm" role="alertdialog" aria-modal="true" aria-labelledby="confirm-title"
           aria-describedby="confirm-message" (click)="$event.stopPropagation()">
        <div class="modal-header"><h2 id="confirm-title">{{ title }}</h2></div>
        <div class="modal-body"><p id="confirm-message">{{ message }}</p></div>
        <div class="modal-footer">
          <button class="btn btn-secondary" type="button" autofocus [disabled]="busy" (click)="cancel.emit()">Cancel</button>
          <button class="btn btn-danger" type="button" [disabled]="busy" (click)="confirm.emit()">
            {{ busy ? 'Working…' : confirmLabel }}
          </button>
        </div>
      </div>
    </div>
  `,
})
export class ConfirmDialogComponent {
  @Input() title = 'Confirm action';
  @Input() message = '';
  @Input() confirmLabel = 'Confirm';
  @Input() busy = false;
  @Output() confirm = new EventEmitter<void>();
  @Output() cancel = new EventEmitter<void>();

  @HostListener('document:keydown.escape')
  close(): void {
    if (!this.busy) this.cancel.emit();
  }
}
