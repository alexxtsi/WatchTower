import { inject, Injectable, signal } from '@angular/core';
import { CanActivateFn, Router } from '@angular/router';
import { WatchTowerApi } from './api';

@Injectable({ providedIn: 'root' })
export class AuthService {
  private readonly api = inject(WatchTowerApi);
  private readonly router = inject(Router);
  readonly username = signal<string | null>(null);
  readonly notice = signal('');

  async restoreSession(): Promise<boolean> {
    try {
      const username = await this.api.currentSession();
      if (!username && this.username()) {
        this.notice.set('Session unavailable. Check that cookies are enabled and sign in again.');
      }
      this.username.set(username);
      return username !== null;
    } catch {
      this.api.clearSession();
      this.username.set(null);
      this.notice.set('Authentication service is unavailable. Try again shortly.');
      return false;
    }
  }

  async login(username: string, password: string): Promise<void> {
    this.notice.set('');
    this.username.set(await this.api.login(username, password));
    await this.router.navigateByUrl('/', { replaceUrl: true });
  }

  async logout(): Promise<void> {
    await this.api.logout();
    await this.leaveDashboard('');
  }

  expireSession(): void {
    if (this.username()) {
      void this.leaveDashboard('Session expired. Please sign in again.');
    }
  }

  private async leaveDashboard(message: string): Promise<void> {
    this.api.clearSession();
    this.username.set(null);
    this.notice.set(message);
    await this.router.navigateByUrl('/login', { replaceUrl: true });
  }
}

export const requireSession: CanActivateFn = async () => {
  const auth = inject(AuthService);
  const router = inject(Router);
  return (await auth.restoreSession()) || router.createUrlTree(['/login']);
};
