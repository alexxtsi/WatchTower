// Browser smoke test against a disposable local deployment and a local ChromeDriver.
import assert from 'node:assert/strict';
import { setTimeout as delay } from 'node:timers/promises';
import { randomUUID } from 'node:crypto';

const driver = 'http://127.0.0.1:9515';
const origin = 'http://127.0.0.1:8080';
const target = process.env.WT_SMOKE_TARGET;
assert.ok(target, 'Set WT_SMOKE_TARGET to a controlled, authorized endpoint returning 204 for HEAD.');
const name = `WT-209 smoke ${randomUUID()}`;
let session;

async function command(method, path, body) {
  const response = await fetch(driver + (session ? `/session/${session}` : '') + path, {
    method, headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body),
  });
  const { value } = await response.json();
  if (!response.ok) throw new Error(`ChromeDriver: ${value?.error ?? response.status}`);
  return value;
}

function browser(script, ...args) {
  return command('POST', '/execute/sync', { script, args });
}

async function waitFor(label, script, ...args) {
  const deadline = Date.now() + 90000;
  while (Date.now() < deadline) {
    if (await browser(script, ...args)) return;
    await delay(200);
  }
  throw new Error(`Timed out: ${label}`);
}

async function field(selector, value) {
  await browser(`
    const el = document.querySelector(arguments[0]);
    el.value = arguments[1];
    el.dispatchEvent(new Event(el.tagName === 'SELECT' ? 'change' : 'input', { bubbles: true }));
  `, selector, value);
}

async function click(selector, text) {
  await browser(`
    const el = [...document.querySelectorAll(arguments[0])].find(
      node => node.textContent.trim().includes(arguments[1]));
    if (!el) throw new Error('Missing element: ' + arguments[0] + ' ' + arguments[1]);
    if (el.disabled) throw new Error('Element disabled: ' + arguments[1]);
    el.click();
  `, selector, text);
}

async function menuAction(label) {
  await browser(`
    const row = [...document.querySelectorAll('.monitor-row')].find(
      el => el.querySelector('.monitor-name')?.textContent.trim() === arguments[0]);
    if (!row) throw new Error('Monitor row not found');
    row.querySelector('.monitor-actions button').click();
  `, name);
  await click('.context-menu button', label);
}

function feedback(text) {
  return waitFor(text, `return [...document.querySelectorAll('[role=status]')].some(
    el => el.textContent.includes(arguments[0]));`, text);
}

function rowHasStatus(status) {
  return waitFor(status, `const row = [...document.querySelectorAll('.monitor-row')].find(
    el => el.querySelector('.monitor-name')?.textContent.trim() === arguments[0]);
    return row && row.querySelector('.status-badge')?.textContent.trim() === arguments[1];`, name, status);
}

try {
  const created = await command('POST', '/session', { capabilities: { alwaysMatch: { browserName: 'chrome',
    unhandledPromptBehavior: 'ignore' } } });
  session = created.sessionId;
  await command('POST', '/url', { url: origin });
  console.log('Sign in in the ChromeDriver window within 90 seconds.');
  await waitFor('dashboard', `return !!document.querySelector('.sidebar');`);

  await click('a', 'Monitors');
  await waitFor('monitors page', `return document.querySelector('h1')?.textContent.trim() === 'Monitors';`);
  await click('button', 'Add monitor');
  await waitFor('create dialog', `return !!document.querySelector('wt-monitor-form #monitor-name:not(:disabled)');`);
  await field('#monitor-name', name);
  await field('#monitor-url', 'http://127.0.0.1:8000/denied');
  await click('wt-monitor-form button[type=submit]', 'Create monitor');
  await waitFor('policy rejection', `return document.querySelector('wt-monitor-form [role=alert]')?.textContent.includes('prohibited');`);
  await field('#monitor-url', target);
  await click('wt-monitor-form button[type=submit]', 'Create monitor');
  await feedback('created.');
  await rowHasStatus('PENDING');

  await field('#monitor-search', name);
  await menuAction('Edit');
  await waitFor('advanced settings', `return !!document.querySelector('#monitor-description');`);
  await field('#monitor-description', 'Configured through the dashboard');
  await field('#monitor-method', 'HEAD');
  await field('#monitor-expected', '204');
  await click('wt-monitor-form button[type=submit]', 'Save changes');
  await feedback('updated.');

  await menuAction('Pause');
  await feedback('paused.');
  await command('POST', '/refresh', {});
  await rowHasStatus('PAUSED');

  await click('.monitor-name', name);
  await waitFor('monitor details', `return document.querySelector('h1')?.textContent.trim() === arguments[0];`, name);
  await waitFor('persisted HTTP config', `return document.querySelector('.detail-list')?.textContent.includes('204');`);
  await click('button', 'Resume');
  await feedback('Monitor resumed.');
  await click('button', 'Check now');
  await feedback('Manual check completed:');
  await waitFor('history rows', `return document.querySelectorAll('.data-table tbody tr').length > 0;`);
  await waitFor('monitor up', `return document.querySelector('.panel-header .status-badge')?.textContent.trim() === 'UP';`);

  await click('a', 'Incidents');
  await waitFor('incidents page', `return document.querySelector('h1')?.textContent.trim() === 'Incidents';`);
  await click('a', 'Notifications');
  await waitFor('notifications page', `return document.querySelector('h1')?.textContent.trim() === 'Notifications';`);
  await click('a', 'Monitors');

  await field('#monitor-search', name);
  await click('.monitor-name', name);
  await waitFor('monitor details', `return document.querySelector('h1')?.textContent.trim() === arguments[0];`, name);
  await click('button', 'Delete');
  await waitFor('delete confirmation', `return !!document.querySelector('wt-confirm-dialog');`);
  await click('wt-confirm-dialog button', 'Delete monitor');
  await waitFor('returned to monitors', `return document.querySelector('h1')?.textContent.trim() === 'Monitors';`);
  await field('#monitor-search', name);
  await waitFor('monitor deleted', `return document.querySelectorAll('.monitor-row').length === 0;`);
  console.log('Monitor management browser smoke test passed.');
} finally {
  if (session) await command('DELETE', '');
}
