import { ChangeDetectorRef, Component, ElementRef, HostListener, inject, ViewChild } from '@angular/core';
import { NavigationEnd, Router, RouterLink, RouterLinkActive, RouterOutlet } from '@angular/router';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { AuthService } from './auth';

@Component({
  selector: 'wt-shell',
  imports: [RouterOutlet, RouterLink, RouterLinkActive],
  template: `
    <a class="skip-link" href="#main-content" [inert]="sidebarOpen">Skip to content</a>
    <div class="app-shell" [class.sidebar-open]="sidebarOpen">
      <aside id="app-sidebar" class="sidebar" aria-label="Primary navigation">
        <a class="brand" routerLink="/" (click)="closeSidebar()">
          <img class="brand-mark" width="35" height="35" src="assets/brand/watchtower.svg" alt="">
          <span>WatchTower</span>
        </a>
        @if (sidebarOpen) { <button #dismiss class="icon-btn wt-close" aria-label="Close navigation" (click)="closeSidebar()">×</button> }
        <span class="wt-group-label">Workspace</span>
        <nav class="sidebar-nav" aria-label="Workspace">
          @for (link of links; track link.path) {
            <a class="nav-link" [routerLink]="link.path" routerLinkActive="active"
               ariaCurrentWhenActive="page" [routerLinkActiveOptions]="{ exact: link.exact }" (click)="closeSidebar()">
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
                @case ('settings') {
                  <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" aria-hidden="true">
                    <path d="M12 3l8 3v6c0 4-4 7-8 9-4-2-8-5-8-9V6z"/><path d="m8 12 3 3 5-6"/>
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
        <div class="wt-landscape" aria-hidden="true"></div>
        <div class="sidebar-footer wt-account">
          <span class="wt-avatar" aria-hidden="true">{{ auth.username()?.charAt(0)?.toUpperCase() }}</span>
          <div class="user-block">
            <span class="user-label">Signed in as</span>
            <span class="user-name">{{ auth.username() }}</span>
          </div>
          <button class="btn btn-sm btn-logout" type="button" aria-label="Log out" title="Log out" (click)="logout()">
            <svg class="wt-icon" viewBox="0 0 24 24" aria-hidden="true"><path d="M10 4H4v16h6m-2-8h13m-5-5 5 5-5 5"/></svg>
          </button>
        </div>
      </aside>
      @if (sidebarOpen) { <div class="sidebar-backdrop" (click)="closeSidebar()" aria-hidden="true"></div> }
      <div class="main-shell" [inert]="sidebarOpen">
        <header class="mobile-header">
          <button #trigger class="icon-btn" type="button" aria-label="Open navigation" aria-controls="app-sidebar"
                  [attr.aria-expanded]="sidebarOpen" (click)="openSidebar()">☰</button>
          <a class="brand" routerLink="/" (click)="closeSidebar()">
            <img class="brand-mark" width="35" height="35" src="assets/brand/watchtower.svg" alt="">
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
  private readonly changes = inject(ChangeDetectorRef);
  @ViewChild('trigger') trigger!: ElementRef<HTMLButtonElement>;
  @ViewChild('dismiss') dismiss?: ElementRef<HTMLButtonElement>;
  protected readonly auth = inject(AuthService);
  sidebarOpen = false;
  readonly links = [
    { path: '/', label: 'Overview', icon: 'overview', exact: true },
    { path: '/monitors', label: 'Monitors', icon: 'monitors', exact: false },
    { path: '/incidents', label: 'Incidents', icon: 'incidents', exact: false },
    { path: '/notifications', label: 'Notifications', icon: 'notifications', exact: false },
    { path: '/settings/target-security', label: 'Settings · Target Security', icon: 'settings', exact: false },
  ];

  constructor() {
    inject(Router).events.pipe(takeUntilDestroyed()).subscribe(event => {
      if (event instanceof NavigationEnd) this.closeSidebar();
    });
  }

  openSidebar(): void {
    this.sidebarOpen = true;
    this.changes.detectChanges();
    this.dismiss?.nativeElement.focus();
  }

  @HostListener('window:resize')
  onResize(): void {
    if (window.innerWidth > 900) this.closeSidebar();
  }

  @HostListener('document:keydown.escape')
  closeSidebar(): void {
    if (!this.sidebarOpen) return;
    this.sidebarOpen = false;
    this.changes.detectChanges();
    this.trigger.nativeElement.focus();
  }

  async logout(): Promise<void> {
    try {
      await this.auth.logout();
    } catch {
      this.auth.expireSession();
    }
  }
}
