import assert from 'node:assert/strict';
import test from 'node:test';
import { overviewSample } from '../src/ui.ts';

function row(id, name, status, history, enabled = true) {
  return {monitor: {id, name, status, enabled}, history};
}

function check(second, healthy = true) {
  return {checked_at: new Date(second * 1000).toISOString(), healthy, elapsed_ms: second};
}

test('signals show the latest 20 actual checks, oldest first without mutating history', () => {
  const history = Array.from({length: 23}, (_, i) => check(23 - i, i !== 0));
  const sample = overviewSample([row(1, 'Web', 'down', history)]);
  assert.deepEqual(sample.signals[0].checks, history.slice(0, 20).reverse());
  assert.equal(history[0].elapsed_ms, 23);
  assert.equal(sample.total, 20);
  assert.equal(sample.passed, 19);
  assert.equal(sample.recent.length, 8);
  assert.equal(sample.recent[0].observation.elapsed_ms, 23);
});

test('failed fetch is distinct from empty history and neither invents observations', () => {
  const sample = overviewSample([row(1, 'A', 'pending', []), row(2, 'B', 'pending', null)]);
  assert.equal(sample.unavailable, 1);
  assert.deepEqual(sample.signals.map(r => r.checks), [[], null]);
  assert.deepEqual([sample.total, sample.availability, sample.average], [0, '—', '—']);
});

test('six signals prioritize failures then name; paused results still contribute to the aggregate', () => {
  const rows = [
    row(1, 'Paused', 'down', [check(60, false)], false), row(2, 'Z', 'down', []),
    row(3, 'A', 'down', [check(20)]), row(4, 'Pending', 'pending', []),
    ...['C', 'A', 'B'].map((name, index) => row(index + 5, name, 'up', [])),
  ];
  const sample = overviewSample(rows);
  assert.deepEqual(sample.signals.map(r => r.monitor.id), [3, 2, 4, 6, 7, 5]);
  assert.equal(sample.availability, '50.0%');
  assert.equal(sample.average, '40 ms');
  assert.equal(sample.failed, 1);
});
