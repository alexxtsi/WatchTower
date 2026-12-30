import { Component } from '@angular/core';
import { bootstrapApplication } from '@angular/platform-browser';
import { provideRouter, RouterOutlet } from '@angular/router';
import { requireSession } from './auth';
import { IncidentsPage } from './incidents';
import { LoginPage } from './login';
import { MonitorDetailsPage } from './monitor-details';
import { MonitorsPage } from './monitors';
import { NotificationsPage } from './notifications';
import { OverviewPage } from './overview';
import { ShellComponent } from './shell';
import { TargetSecurityPage } from './target-security';

@Component({
  selector: 'wt-app',
  imports: [RouterOutlet],
  template: '<router-outlet />',
})
class App {}

bootstrapApplication(App, {
  providers: [
    provideRouter([
      { path: 'login', component: LoginPage },
      {
        path: '',
        component: ShellComponent,
        canActivate: [requireSession],
        children: [
          { path: '', pathMatch: 'full', component: OverviewPage },
          { path: 'monitors', component: MonitorsPage },
          { path: 'monitors/:id', component: MonitorDetailsPage },
          { path: 'incidents', component: IncidentsPage },
          { path: 'notifications', component: NotificationsPage },
          { path: 'settings/target-security', component: TargetSecurityPage },
        ],
      },
      { path: '**', redirectTo: '' },
    ]),
  ],
});
