export type WateringStatus = 'due' | 'done' | 'skipped';

export interface Crop { id: string; name: string; plot_id: string; sown_on: string; water_every_days: number }
export interface Plot { id: string; name: string; size_m2: number }
export interface WateringTask {
  id: string;
  crop_id: string;
  due_on: string;
  status: WateringStatus;
  done_at: string | null;
}
export interface RainfallDay { day: string; mm: number }
export interface Settings { postcode: string; day_start_hour: number }
