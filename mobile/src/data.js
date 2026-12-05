import bundle from '../assets/app_data.json';

export const DATA = bundle;

export const cowById = (id) => DATA.animals.find((a) => a.id === id);

export const eventOf = (id) => DATA.events.find((e) => e.animal === id);

export const tierOf = (risk) =>
  risk >= DATA.meta.alert_thr ? 'alert' : risk >= DATA.meta.watch_thr ? 'watch' : 'ok';

export const latestRisk = (id) => {
  const s = cowById(id)?.series;
  return s ? s[s.length - 1] : null;
};
