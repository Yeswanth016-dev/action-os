import test from 'node:test';
import assert from 'node:assert/strict';
import {ensureApi} from '../scripts/api-ready.mjs';

test('reuses a running API without starting or stopping it', async () => {
  const result = await ensureApi({probe: async () => true, start: () => assert.fail('unexpected start')});
  assert.equal(result, null);
});

test('starts the missing local API and waits for readiness before serving the UI', async () => {
  let probes = 0, waits = 0;
  const child = {exitCode: null, kill: () => assert.fail('unexpected stop')};
  const result = await ensureApi({probe: async () => ++probes >= 3, start: () => child,
    wait: async () => { waits++; }});
  assert.equal(result, child);
  assert.equal(waits, 1);
});

test('cleans up a failed startup and does not replace a custom target', async () => {
  let killed = false;
  await assert.rejects(ensureApi({probe: async () => false,
    start: () => ({exitCode: null, kill: () => { killed = true; }}),
    wait: async () => {}, attempts: 1}), /did not become ready/);
  assert.equal(killed, true);
  await assert.rejects(ensureApi({probe: async () => false, customTarget: true,
    start: () => assert.fail('unexpected start')}), /configured ACTION_OS_API_URL/);
});
