import { Component, inject } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { ApiError } from './api';
import { AuthService } from './auth';

@Component({
  selector: 'wt-login',
  imports: [FormsModule],
  template: `
    <main class="login-page">
      <div class="login-card">
        <div class="login-brand"><img class="brand-mark" width="35" height="35" src="assets/brand/watchtower.svg" alt=""><span>WatchTower</span></div>
        <h1>Sign in</h1>
        <p>Use the administrator account to access the monitoring workspace.</p>
        <form class="login-form" (ngSubmit)="login()" aria-label="Sign in" novalidate>
          <div class="field">
            <label for="login-username">Username</label>
            <input id="login-username" name="username" autocomplete="username"
                   [(ngModel)]="username" required [disabled]="busy">
          </div>
          <div class="field">
            <label for="login-password">Password</label>
            <input id="login-password" name="password" type="password" autocomplete="current-password"
                   [(ngModel)]="password" required [disabled]="busy">
          </div>
          <button class="btn btn-primary" [disabled]="busy || !username.trim() || !password">
            {{ busy ? 'Signing in…' : 'Sign in' }}
          </button>
          @if (error || auth.notice()) { <p class="alert alert-error" role="alert">{{ error || auth.notice() }}</p> }
        </form>
      </div>
    </main>
  `,
})
export class LoginPage {
  protected readonly auth = inject(AuthService);
  username = '';
  password = '';
  busy = false;
  error = '';

  async login(): Promise<void> {
    if (this.busy || !this.username.trim() || !this.password) return;
    this.busy = true;
    this.error = '';
    const password = this.password;
    this.password = '';

    try {
      await this.auth.login(this.username.trim(), password);
    } catch (error) {
      const status = error instanceof ApiError ? error.status : 0;
      switch (status) {
        case 401:
          this.error = 'Invalid username or password.';
          break;
        case 403:
          this.error = 'Sign-in is not allowed from this address.';
          break;
        case 429:
          this.error = 'Too many sign-in attempts. Try again in a minute.';
          break;
        default:
          this.error = 'Unable to sign in. Try again shortly.';
      }
    } finally {
      this.busy = false;
    }
  }
}
