import { useEffect, useState } from 'react';
import { supabase } from './supabase';
import type { Crop, Plot } from './types';

export function usePlots() {
  const [plots, setPlots] = useState<Plot[]>([]);
  const [crops, setCrops] = useState<Crop[]>([]);

  useEffect(() => {
    supabase.from('plots').select('*').order('name').then(({ data }) => setPlots(data ?? []));
    supabase.from('crops').select('*').order('name').then(({ data }) => setCrops(data ?? []));
  }, []);

  return { plots, cropsIn: (plotId: string) => crops.filter((c) => c.plot_id === plotId) };
}
