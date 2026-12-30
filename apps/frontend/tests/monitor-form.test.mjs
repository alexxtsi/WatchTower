import assert from 'node:assert/strict';
import test from 'node:test';
import { formError, matchesMonitor, monitorForm } from '../src/monitor-config.ts';

const probe = { ...monitorForm(), name: 'Inventory', url: 'http://127.0.0.1:8000/healthy' };

test('new and edited monitors preserve their configuration independently', () => {
  assert.equal(formError(probe), '');
  assert.equal(probe.expected_status_code, null);
  const saved = { ...probe, method: 'HEAD', enabled: false, expected_status_code: 204 };
  const draft = monitorForm(saved);
  assert.deepEqual(draft, saved);
  draft.enabled = true;
  assert.equal(saved.enabled, false);
});

test('validate the form before sending it', () => {
  for (const overrides of [
    { name: ' ' }, { url: 'broken' }, { url: 'tcp://localhost:8000' },
    { url: 'http://user:password@localhost' }, { url: probe.url + '?token=example' },
    { timeout_seconds: 0 }, { interval_seconds: 9 }, { expected_status_code: 600 },
    { failure_threshold: 1.5 },
  ]) assert.ok(formError({ ...probe, ...overrides }));
});

test('search and status filter compose; pause takes precedence over the last result', () => {
  const paused = { ...probe, enabled: false, status: 'up' };
  assert.ok(matchesMonitor(paused, ' INVENT ', 'paused'));
  assert.ok(matchesMonitor(paused, '8000', ''));
  assert.ok(!matchesMonitor(paused, '', 'up'));
  assert.ok(!matchesMonitor(paused, 'missing', 'paused'));
});

test('blocked checks do not count as outages; pause still takes precedence', () => {
  const monitor = { ...probe, status: 'down', policy_blocked: 'Approval required' };
  assert.ok(matchesMonitor(monitor, '', 'blocked'));
  assert.ok(!matchesMonitor(monitor, '', 'down'));
  assert.ok(matchesMonitor({ ...monitor, enabled: false }, '', 'paused'));
});
