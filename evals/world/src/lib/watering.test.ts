import { expect, test } from 'vitest';
import { todayRows } from './watering';

test('only today, by crop name', () => {
  const crop = (id: string, name: string) => ({ id, name, plot_id: 'p', sown_on: '2026-04-01', water_every_days: 2 });
  const task = (id: string, crop_id: string, due_on: string) => ({ id, crop_id, due_on, status: 'due' as const, done_at: null });
  const rows = todayRows([task('1', 'b', '2026-06-01'), task('2', 'a', '2026-06-01'), task('3', 'a', '2026-06-02')], [crop('a', 'Beans'), crop('b', 'Chard')], '2026-06-01');
  expect(rows.map((r) => r.crop.name)).toEqual(['Beans', 'Chard']);
});
