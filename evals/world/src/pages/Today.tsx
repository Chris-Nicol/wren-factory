import { todayRows } from '../lib/watering';
import { useToday } from '../lib/useToday';

export default function Today() {
  const { tasks, crops, today, loading, error, setStatus } = useToday();
  if (loading) return <main className="ps-page"><div className="ps-skeleton" /></main>;
  if (error) return <main className="ps-page"><p className="ps-error">Couldn't load today's watering. Pull down to try again.</p></main>;
  const rows = todayRows(tasks, crops, today);
  return (
    <main className="ps-page">
      <h1 className="ps-title">Today</h1>
      <section className="ps-card">
        {rows.length === 0 && <p className="ps-empty">Nothing to water today.</p>}
        {rows.map(({ task, crop }) => (
          <div className="ps-row" key={task.id}>
            <span className="ps-row__name">{crop.name}</span>
            {task.status === 'due' ? (
              <>
                <button className="ps-btn" onClick={() => setStatus(task.id, 'done')}>Done</button>
                <button className="ps-btn ps-btn--quiet" onClick={() => setStatus(task.id, 'skipped')}>Skip</button>
              </>
            ) : (
              <span className="ps-tag">{task.status === 'done' ? 'Done' : 'Skipped'}</span>
            )}
          </div>
        ))}
      </section>
    </main>
  );
}
