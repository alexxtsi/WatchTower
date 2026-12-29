import { Component, inject } from '@angular/core';
import { RouterLink, RouterLinkActive, RouterOutlet } from '@angular/router';
import { AuthService } from './auth';

@Component({
  selector: 'wt-shell',
  imports: [RouterOutlet, RouterLink, RouterLinkActive],
  template: `
    <a class="skip-link" href="#main-content">Skip to content</a>
    <div class="app-shell" [class.sidebar-open]="sidebarOpen">
      <aside id="app-sidebar" class="sidebar" aria-label="Primary navigation">
        <a class="brand" routerLink="/" (click)="closeSidebar()">
          <span class="brand-mark" aria-hidden="true">WT</span>
          <span>WatchTower</span>
        </a>
        <nav class="sidebar-nav" aria-label="Workspace">
          @for (link of links; track link.path) {
            <a class="nav-link" [routerLink]="link.path" routerLinkActive="active"
               [routerLinkActiveOptions]="{ exact: link.exact }" (click)="closeSidebar()">
              @switch (link.icon) {
                @case ('overview') {
                  <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" aria-hidden="true">
                    <rect x="3" y="3" width="7" height="7" rx="1"/><rect x="14" y="3" width="7" height="7" rx="1"/>
                    <rect x="3" y="14" width="7" height="7" rx="1"/><rect x="14" y="14" width="7" height="7" rx="1"/>
                  </svg>
                }
                @case ('monitors') {
                  <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" aria-hidden="true">
                    <path d="M3 12h4l3-7 4 14 3-7h4"/>
                  </svg>
                }
                @case ('incidents') {
                  <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" aria-hidden="true">
                    <path d="M12 3 2.5 20h19L12 3Z"/><path d="M12 9v5"/><path d="M12 17.5v.1"/>
                  </svg>
                }
                @default {
                  <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" aria-hidden="true">
                    <path d="M18 8a6 6 0 0 0-12 0c0 7-3 7-3 9h18c0-2-3-2-3-9Z"/><path d="M10 21h4"/>
                  </svg>
                }
              }
              <span>{{ link.label }}</span>
            </a>
          }
        </nav>
        <div class="sidebar-footer">
          <div class="user-block">
            <span class="user-label">Signed in as</span>
            <span class="user-name">{{ auth.username() }}</span>
          </div>
          <button class="btn btn-sm btn-logout" type="button" (click)="logout()">Log out</button>
        </div>
      </aside>
      @if (sidebarOpen) { <div class="sidebar-backdrop" (click)="closeSidebar()" aria-hidden="true"></div> }
      <div class="main-shell">
        <header class="mobile-header">
          <button class="icon-btn" type="button" aria-label="Open navigation" aria-controls="app-sidebar"
                  [attr.aria-expanded]="sidebarOpen" (click)="sidebarOpen = true">☰</button>
          <a class="brand" routerLink="/" (click)="closeSidebar()">
            <span class="brand-mark" aria-hidden="true">WT</span>
            <span>WatchTower</span>
          </a>
        </header>
        <main id="main-content" class="content" tabindex="-1">
          <router-outlet />
        </main>
      </div>
    </div>
  `,
})
export class ShellComponent {
  protected readonly auth = inject(AuthService);
  sidebarOpen = false;
  readonly links = [
    { path: '/', label: 'Overview', icon: 'overview', exact: true },
    { path: '/monitors', label: 'Monitors', icon: 'monitors', exact: false },
    { path: '/incidents', label: 'Incidents', icon: 'incidents', exact: false },
    { path: '/notifications', label: 'Notifications', icon: 'notifications', exact: false },
  ];

  closeSidebar(): void {
    this.sidebarOpen = false;
  }

  async logout(): Promise<void> {
    try {
      await this.auth.logout();
    } catch {
      this.auth.expireSession();
    }
  }
}
