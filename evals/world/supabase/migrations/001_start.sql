create table plots (id uuid primary key default gen_random_uuid(), name text not null, size_m2 numeric not null);
create table crops (id uuid primary key default gen_random_uuid(), name text not null, plot_id uuid not null references plots, sown_on date not null, water_every_days int not null);
create table watering_tasks (
  id uuid primary key default gen_random_uuid(),
  crop_id uuid not null references crops,
  due_on date not null,
  status text not null default 'due' check (status in ('due', 'done', 'skipped')),
  done_at timestamptz
);
create table rainfall_days (day date primary key, mm numeric not null);
create table settings (id int primary key default 1 check (id = 1), postcode text not null, day_start_hour int not null default 6);
alter table plots enable row level security;
alter table crops enable row level security;
alter table watering_tasks enable row level security;
alter table rainfall_days enable row level security;
alter table settings enable row level security;
create policy "Owner only" on plots for all to authenticated using (true) with check (true);
create policy "Owner only" on crops for all to authenticated using (true) with check (true);
create policy "Owner only" on watering_tasks for all to authenticated using (true) with check (true);
create policy "Owner only" on rainfall_days for all to authenticated using (true) with check (true);
create policy "Owner only" on settings for all to authenticated using (true) with check (true);
-- Fern is the only account: sign-ups are off.
