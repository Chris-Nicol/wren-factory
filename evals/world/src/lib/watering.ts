import type { Crop, WateringTask } from './types';

export interface TodayRow { task: WateringTask; crop: Crop }

/** Today's rows, in crop name order whatever their status. */
export function todayRows(tasks: WateringTask[], crops: Crop[], today: string): TodayRow[] {
  const byId = new Map(crops.map((c) => [c.id, c]));
  return tasks
    .filter((t) => t.due_on === today && byId.has(t.crop_id))
    .map((task) => ({ task, crop: byId.get(task.crop_id)! }))
    .sort((a, b) => a.crop.name.localeCompare(b.crop.name));
}
