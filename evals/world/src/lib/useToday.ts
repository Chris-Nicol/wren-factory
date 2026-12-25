import { useEffect, useState } from 'react';
import { supabase } from './supabase';
import type { Crop, WateringStatus, WateringTask } from './types';

export function useToday() {
  const today = new Date().toISOString().slice(0, 10);
  const [tasks, setTasks] = useState<WateringTask[]>([]);
  const [crops, setCrops] = useState<Crop[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(false);

  useEffect(() => {
    Promise.all([
      supabase.from('watering_tasks').select('*').eq('due_on', today),
      supabase.from('crops').select('*'),
    ]).then(([t, c]) => {
      setError(Boolean(t.error || c.error));
      setTasks(t.data ?? []);
      setCrops(c.data ?? []);
      setLoading(false);
    });
  }, [today]);

  async function setStatus(id: string, status: WateringStatus) {
    const done_at = status === 'done' ? new Date().toISOString() : null;
    await supabase.from('watering_tasks').update({ status, done_at }).eq('id', id);
    setTasks((all) => all.map((t) => (t.id === id ? { ...t, status, done_at } : t)));
  }

  return { tasks, crops, today, loading, error, setStatus };
}
