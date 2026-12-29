import test from 'node:test';
import assert from 'node:assert/strict';
import {dashboardDateKey, taskProgress, nextScheduled, completedDays} from '../src/dashboard-data.mjs';

test('dashboard progress uses completed, open and awaiting tasks', () => {
  assert.deepEqual(taskProgress(null), {total:0, percent:0});
  assert.deepEqual(taskProgress({completed_tasks:2, open_tasks:3, awaiting_confirmation_tasks:1}), {total:6, percent:33});
});

test('completion chart groups UTC timestamps into IST days', () => {
  assert.equal(dashboardDateKey('2026-12-25T20:00:00Z'), '2026-12-26');
  assert.deepEqual(completedDays([{date:'2026-12-26'}], [
    {completed_at:'2026-12-25T20:00:00Z'}, {completed_at:null},
  ]), [{date:'2026-12-26', completed:1}]);
});

test('next activity excludes finished time slots and sorts by start', () => {
  const items = [
    {at:'2026-12-26T10:00:00Z', minutes:30},
    {at:'2026-12-26T08:00:00Z', minutes:15},
    {at:'2026-12-26T09:00:00Z', minutes:30},
  ];
  assert.equal(nextScheduled(items, '2026-12-26T09:10:00Z'), items[2]);
  assert.equal(nextScheduled(items, '2026-12-26T11:00:00Z'), undefined);
  assert.equal(nextScheduled([{at:'2026-12-26T10:00:00Z', minutes:30, status:'completed'}], '2026-12-26T09:00:00Z'), undefined);
});
