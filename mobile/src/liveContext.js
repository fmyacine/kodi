import React, { createContext, useContext, useEffect, useRef, useState } from 'react';
import Constants from 'expo-constants';
import { DATA } from './data';

const hostUri = Constants?.expoConfig?.hostUri || '';
const host = hostUri ? hostUri.split(':')[0] : 'localhost';
export const DEFAULT_URL = `ws://${host}:8000/ws`;

const LiveCtx = createContext(null);

export function LiveProvider({ children }) {
  const [mode, setMode] = useState('server');          // 'server' | 'replay'
  const [url, setUrl] = useState(DEFAULT_URL);
  const [status, setStatus] = useState('idle');        // idle|connecting|live|done
  const [day, setDay] = useState(0);
  const [totalDays, setTotalDays] = useState(DATA.meta.sim_days);
  const [readings, setReadings] = useState(0);
  const [cows, setCows] = useState({});
  const [alerts, setAlerts] = useState([]);
  const [serverDone, setServerDone] = useState(false);
  const [acked, setAcked] = useState({});
  const [banner, setBanner] = useState(null);
  const [lastMsgAt, setLastMsgAt] = useState(null);
  const [speed, setSpeed] = useState(0.8);
  const ws = useRef(null);
  const timer = useRef(null);
  const alertsAll = useRef([]);
  const prevTier = useRef({});

  // ------------------------------------------------------------ server mode
  const connect = () => {
    try {
      setStatus('connecting');
      setCows({}); setAlerts([]); alertsAll.current = []; prevTier.current = {};
      setAcked({}); setDay(0); setReadings(0); setServerDone(false);
      const s = new WebSocket(url);
      ws.current = s;
      s.onopen = () => setStatus('live');
      s.onmessage = (e) => {
        let m; try { m = JSON.parse(e.data); } catch { return; }
        try {
          setLastMsgAt(Date.now());
          if (m.type === 'hello') { setTotalDays(m.total_hours / 24); setServerDone(!m.running); }
          else if (m.type === 'reading') {
            const p = (m.risk === null || m.risk === undefined) ? null : m.risk;
            const tier = m.tier === 'ALERT' ? 'alert' : m.tier === 'watch' ? 'watch' : 'ok';
            setCows((old) => ({ ...old, [m.animal]: { id: m.animal, p, t: m.temp, dtemp: m.dtemp,
                                                      s: m.act, dact: m.dact, tier } }));
            setDay(m.hours / 24);
          } else if (m.type === 'alert') {
            alertsAll.current = [{ animal: m.animal, day: m.hours / 24, temp: m.temp,
                                   risk: m.risk ?? 0 }, ...alertsAll.current];
            setAlerts(alertsAll.current);
            setBanner(m);
            setTimeout(() => setBanner(null), 2800);
          } else if (m.type === 'clock') { setDay(m.hours / 24); setReadings(m.readings); }
          else if (m.type === 'done') { setStatus('done'); setServerDone(true); }
        } catch { /* never crash on a bad message */ }
      };
      s.onerror = () => setStatus('idle');
      s.onclose = () => { if (ws.current === s) setStatus((st) => (st === 'done' ? 'done' : 'idle')); };
    } catch { setStatus('idle'); }
  };

  const disconnect = () => { if (ws.current) ws.current.close(); ws.current = null; setStatus('idle'); };

  const restartServer = async () => {
    const base = url.replace('ws://', 'http://').replace('wss://', 'https://').replace(/\/ws$/, '');
    try {
      await fetch(`${base}/api/restart`, { method: 'POST' });
      setCows({}); setAlerts([]); alertsAll.current = []; prevTier.current = {};
      setAcked({}); setDay(0); setReadings(0); setServerDone(false); setStatus('live');
    } catch { setStatus('idle'); }
  };

  const ack = async (animal) => {
    const base = url.replace('ws://', 'http://').replace('wss://', 'https://').replace(/\/ws$/, '');
    try { await fetch(`${base}/api/decide?animal=${animal}`, { method: 'POST' }); } catch {}
    setAcked((old) => ({ ...old, [animal]: true }));
  };

  // ------------------------------------------------------------ replay mode
  const timesteps = DATA.animals[0].series.map((d) => d.h);
  const startReplay = () => {
    setMode('replay');
    setStatus('live'); setCows({}); setAlerts([]); alertsAll.current = []; prevTier.current = {};
    setAcked({}); setDay(0); setReadings(0); setServerDone(false);
    let i = 0;
    timer.current = setInterval(() => {
      if (i >= timesteps.length) {
        clearInterval(timer.current); setStatus('done'); setServerDone(true); return;
      }
      const h = timesteps[i];
      const next = {};
      DATA.animals.forEach((a) => {
        const d = a.series[i];
        next[a.id] = { id: a.id, p: d.p, t: d.t, s: d.s, dtemp: null, dact: null,
                       tier: d.f ? 'alert' : d.w ? 'watch' : 'ok' };
        if (d.f && prevTier.current[a.id] !== 'alert') {
          alertsAll.current = [{ animal: a.id, day: h, temp: d.t, risk: d.p }, ...alertsAll.current];
        }
        prevTier.current[a.id] = d.f ? 'alert' : d.w ? 'watch' : 'ok';
      });
      setCows(next); setDay(h); setReadings((i + 1) * DATA.meta.n_animals);
      setAlerts(alertsAll.current);
      const latest = alertsAll.current[0];
      if (latest && latest.day === h) { setBanner(latest); setTimeout(() => setBanner(null), 2600); }
      i += 1;
    }, speed * 1000);
  };
  const stopReplay = () => { clearInterval(timer.current); setStatus('idle'); };

  useEffect(() => () => { clearInterval(timer.current); disconnect(); }, []);

  const value = {
    mode, setMode, url, setUrl, status, day, totalDays, readings, cows, alerts,
    serverDone, acked, banner, lastMsgAt, speed, setSpeed,
    connect, disconnect, restartServer, ack, startReplay, stopReplay,
  };
  return <LiveCtx.Provider value={value}>{children}</LiveCtx.Provider>;
}

export const useLive = () => useContext(LiveCtx);
