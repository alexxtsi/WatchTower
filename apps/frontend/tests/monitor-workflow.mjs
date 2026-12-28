// Browser smoke test against a disposable local deployment and a local ChromeDriver.
import assert from 'node:assert/strict';
import { setTimeout as delay } from 'node:timers/promises';
import { randomUUID } from 'node:crypto';

const driver = 'http://127.0.0.1:9515';
const origin = 'http://127.0.0.1:8080';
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

const row = `const row = [...document.querySelectorAll('main > article')].find(
  el => el.querySelector('strong')?.textContent.trim() === arguments[0]);`;

async function action(label) {
  await browser(row + `
    const button = [...row.querySelectorAll('button')].find(el => el.textContent.trim() === arguments[1]);
    if (button.disabled) throw new Error('Action disabled');
    button.click();
  `, name, label);
}

function feedback(text) {
  return waitFor(text, `return !!document.querySelector('.monitor-form button:not(:disabled)') &&
    [...document.querySelectorAll('[role=status]')].some(el => el.textContent.includes(arguments[0]));`, text);
}

try {
  const created = await command('POST', '/session', { capabilities: { alwaysMatch: { browserName: 'chrome',
    unhandledPromptBehavior: 'ignore' } } });
  session = created.sessionId;
  await command('POST', '/url', { url: origin });
  console.log('Sign in in the ChromeDriver window within 90 seconds.');
  await waitFor('dashboard', `return !!document.querySelector('.monitor-form button:not(:disabled)');`);
  await field('[name=name]', name);
  await field('[name=url]', 'http://127.0.0.1:8000/denied');
  await browser(`document.querySelector('.monitor-form button').click();`);
  await waitFor('allowlist rejection', `return document.querySelector('[role=alert]')?.textContent.includes('not allowed');`);
  await field('[name=url]', 'http://127.0.0.1:8000/healthy');
  await browser(`document.querySelector('.monitor-form button').click();`);
  await feedback('Monitor created.');
  await field('input[type=search]', name);
  await action('Edit');
  await field('[name=description]', 'Configured through the dashboard');
  await field('[name=method]', 'HEAD');
  await field('[name=expected]', '204');
  await browser(`document.querySelector('.monitor-form button').click();`);
  await feedback('Monitor updated.');
  await action('Pause');
  await feedback('Monitor paused.');
  await command('POST', '/refresh', {});
  await waitFor('saved paused state', row + `return row?.querySelector('b.paused') && !row.querySelector('button:disabled');`, name);
  await action('View details');
  await waitFor('persisted HTTP config', `return document.querySelector('section[aria-live]')?.textContent.includes('Expected HTTP 204');`);
  await action('Resume');
  await feedback('Monitor resumed.');
  await action('Run Now');
  await feedback('Check completed:');
  assert.ok(await browser(`return !!document.querySelector('section[aria-live] li strong');`));
  await action('Delete');
  await command('POST', '/alert/accept', {});
  await feedback('Monitor deleted.');
  assert.ok(await browser(row + `return !row;`, name));
  console.log('Monitor management browser smoke test passed.');
} finally {
  if (session) await command('DELETE', '');
}
