import { usePlots } from '../lib/usePlots';

export default function Plots() {
  const { plots, cropsIn } = usePlots();
  return (
    <main className="ps-page">
      <h1 className="ps-title">Plots</h1>
      {plots.map((plot) => (
        <section className="ps-card" key={plot.id}>
          <div className="ps-row"><span className="ps-row__name">{plot.name}</span><span className="ps-row__meta">{plot.size_m2} m²</span></div>
          {cropsIn(plot.id).map((crop) => (
            <div className="ps-row" key={crop.id}>
              <span className="ps-row__name">{crop.name}</span>
              <span className="ps-row__meta">every {crop.water_every_days} days</span>
            </div>
          ))}
        </section>
      ))}
    </main>
  );
}
