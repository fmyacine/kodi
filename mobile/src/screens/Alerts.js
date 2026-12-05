import React, { useState } from 'react';
import { View, Text, ScrollView, TouchableOpacity, TextInput, StyleSheet } from 'react-native';
import { MaterialIcons } from '@expo/vector-icons';
import { C, T, tierContainer } from '../theme';
import { useLive } from '../liveContext';

const FILTERS = [
  { key: 'all', label: 'All' },
  { key: 'alert', label: 'High Risk' },
  { key: 'watch', label: 'Watchlist' },
  { key: 'ok', label: 'Healthy' },
];

export default function Alerts() {
  const live = useLive();
  const [filter, setFilter] = useState('all');
  const cows = Object.values(live.cows);
  const nAlert = cows.filter((c) => c.tier === 'alert').length;
  const nWatch = cows.filter((c) => c.tier === 'watch').length;
  const nOk = cows.filter((c) => c.tier === 'ok').length;
  const counts = { all: cows.length, alert: nAlert, watch: nWatch, ok: nOk };

  const shown = cows
    .filter((c) => c.tier !== 'ok')
    .filter((c) => filter === 'all' || c.tier === filter)
    .sort((a, b) => (b.p ?? 0) - (a.p ?? 0));

  return (
    <ScrollView style={{ flex: 1, backgroundColor: C.surface }} contentContainerStyle={{ padding: 16, gap: 20 }}>
      {/* hero */}
      <View style={s.hero}>
        <View style={{ flex: 1, gap: 4 }}>
          <Text style={[T.labelMd, { color: C.inversePrimary, textTransform: 'uppercase' }]}>Immediate Triage</Text>
          <Text style={[T.headlineMd, { color: C.onPrimary }]}>
            {cows.length
              ? nAlert ? `${nAlert} Animal${nAlert > 1 ? 's' : ''} Need Action Now`
                       : nWatch ? `${nWatch} on the watch list` : 'Herd is calm — nothing to do'
              : 'Connecting to the gateway…'}
          </Text>
          <Text style={[T.bodySm, { color: C.inversePrimary }]}>
            {cows.length
              ? `live risk from ${cows.length} tags · ${nAlert} high risk · ${nWatch} watch · ${nOk} healthy`
              : 'start the server on the PC:  python src/server.py'}
          </Text>
        </View>
        <View style={s.heroIcon}>
          <MaterialIcons name="priority-high" size={22} color={C.onAccent} />
        </View>
      </View>

      {/* connection controls (compact) */}
      {live.mode === 'server' && (
        <View style={{ gap: 8 }}>
          <View style={{ flexDirection: 'row', gap: 8 }}>
            <TextInput value={live.url} onChangeText={live.setUrl} style={s.input}
                       autoCapitalize="none" autoCorrect={false} placeholder="ws://PC-IP:8000/ws" />
            <TouchableOpacity onPress={live.status === 'live' ? live.disconnect : live.connect}
              style={[s.connectBtn, { backgroundColor: live.status === 'live' ? C.error : C.primary }]}>
              <Text style={[T.labelLg, { color: '#fff' }]}>
                {live.status === 'connecting' ? '…' : live.status === 'live' ? 'stop' : '▶ connect'}
              </Text>
            </TouchableOpacity>
          </View>
          {live.status === 'idle' && (
            <TouchableOpacity onPress={live.startReplay} style={s.linkBtn}>
              <Text style={[T.bodySm, { color: C.onSurfaceVariant }]}>no server? run the offline replay instead</Text>
            </TouchableOpacity>
          )}
          {live.serverDone && (
            <TouchableOpacity onPress={live.restartServer} style={[s.connectBtn, { backgroundColor: C.warning, alignSelf: 'flex-start' }]}>
              <Text style={[T.labelLg, { color: '#fff' }]}>↻ simulation finished — restart herd</Text>
            </TouchableOpacity>
          )}
        </View>
      )}

      {live.mode === 'replay' && (
        <View style={{ flexDirection: 'row', gap: 8, alignItems: 'center' }}>
          {[0.4, 0.8, 1.6].map((sp) => (
            <TouchableOpacity key={sp} onPress={() => live.setSpeed(sp)}
              style={[s.chip, live.speed === sp && { backgroundColor: C.primary }]}>
              <Text style={[T.bodySm, { color: live.speed === sp ? '#fff' : C.onSurface }]}>{sp}s</Text>
            </TouchableOpacity>
          ))}
          <TouchableOpacity onPress={live.status === 'live' ? live.stopReplay : live.startReplay}
            style={[s.connectBtn, { backgroundColor: live.status === 'live' ? C.error : C.primary, marginLeft: 'auto' }]}>
            <Text style={[T.labelLg, { color: '#fff' }]}>{live.status === 'live' ? 'stop' : '▶ replay'}</Text>
          </TouchableOpacity>
        </View>
      )}

      {/* alert banner */}
      {live.banner && (
        <View style={s.banner}>
          <MaterialIcons name="warning" size={18} color="#fff" />
          <Text style={{ color: '#fff', fontWeight: '800', flex: 1 }}>
            cow {live.banner.animal}: risk {live.banner.risk?.toFixed ? live.banner.risk.toFixed(2) : live.banner.risk}
            {live.banner.temp ? `, temp ${live.banner.temp}°C` : ''} — check at next milking
          </Text>
        </View>
      )}

      {/* filter chips */}
      <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8 }}>
        {FILTERS.map((f) => (
          <TouchableOpacity key={f.key} onPress={() => setFilter(f.key)}
            style={[s.chip, filter === f.key && { backgroundColor: C.primary, borderColor: C.primary }]}>
            <Text style={[T.labelMd, { color: filter === f.key ? '#fff' : C.onSurface }]}>
              {f.label} ({counts[f.key]})
            </Text>
          </TouchableOpacity>
        ))}
      </View>

      {/* priority alerts */}
      <View style={{ gap: 12 }}>
        <View style={{ flexDirection: 'row', justifyContent: 'space-between', alignItems: 'center' }}>
          <Text style={[T.titleMd, { color: C.onSurface }]}>Priority Alerts</Text>
          <Text style={[T.bodySm, { color: C.onSurfaceVariant }]}>Sorted by risk</Text>
        </View>

        {shown.map((c) => {
          const tc = tierContainer(c.tier);
          const risk = c.p == null ? '…' : c.p.toFixed(2);
          const dt = c.dtemp == null ? '' : ` (${c.dtemp >= 0 ? '+' : ''}${c.dtemp.toFixed(1)}°C)`;
          const da = c.dact == null ? null : `${c.dact >= 0 ? '+' : ''}${Math.round(c.dact)}%`;
          const why = c.dact != null && c.dact < -30 ? 'Sustained drop in steps over recent readings'
            : c.dtemp != null && c.dtemp > 0.6 ? 'Temperature climbing above her own normal'
            : 'Subtle deviation from her own baseline — combined signals';
          return (
            <View key={c.id} style={s.alertCard}>
              <View style={{ flexDirection: 'row', justifyContent: 'space-between', alignItems: 'center' }}>
                <Text style={[T.titleLg, { color: C.onSurface }]}>#C-{String(c.id).padStart(3, '0')} • Dairy Cow</Text>
                <View style={[s.badge, { backgroundColor: tc.bg }]}>
                  <MaterialIcons name={c.tier === 'alert' ? 'warning' : 'visibility'} size={14} color={tc.fg} />
                  <Text style={[T.labelSm, { color: tc.fg }]}>{c.tier === 'alert' ? 'High Risk' : 'Watchlist'}</Text>
                </View>
              </View>
              <View style={s.statsRow}>
                <View style={{ gap: 4 }}>
                  <Text style={[T.labelSm, { color: C.onSurfaceVariant }]}>Temp</Text>
                  <Text style={[T.monoMd, { color: C.onSurface }]}>{c.t}°C{dt}</Text>
                </View>
                <View style={{ gap: 4 }}>
                  <Text style={[T.labelSm, { color: C.onSurfaceVariant }]}>Activity</Text>
                  <Text style={[T.monoMd, { color: (c.dact ?? 0) < 0 ? C.error : C.onSurface }]}>{da || '—'}</Text>
                </View>
              </View>
              <Text style={[T.bodyMd, { color: C.onSurfaceVariant }]}>{why}</Text>
              <TouchableOpacity style={s.decideBtn} onPress={() => live.ack(c.id)}
                disabled={!!live.acked[c.id]}>
                <Text style={[T.labelLg, { color: '#fff' }]}>
                  {live.acked[c.id] ? '✓ Acknowledged — human in the loop' : 'Review & Decide'}
                </Text>
              </TouchableOpacity>
            </View>
          );
        })}

        {shown.length === 0 && filter !== 'all' && (
          <View style={s.empty}>
            <Text style={[T.titleMd, { color: C.success }]}>
              {filter === 'ok' ? `${nOk} cattle within normal baseline` : 'No cattle in this status'}
            </Text>
            <Text style={[T.bodyMd, { color: C.onSurfaceVariant }]}>
              {filter === 'ok'
                ? 'All remaining ear tags report normal temperature and step activity.'
                : 'Nothing to triage right now.'}
            </Text>
          </View>
        )}
        {shown.length === 0 && cows.length > 0 && filter === 'all' && (
          <View style={s.empty}>
            <Text style={[T.titleMd, { color: C.success }]}>All {cows.length} cattle within normal baseline</Text>
            <Text style={[T.bodyMd, { color: C.onSurfaceVariant }]}>
              The model keeps watching — the first deviation raises a card here.
            </Text>
          </View>
        )}
      </View>
    </ScrollView>
  );
}

const s = StyleSheet.create({
  hero: { flexDirection: 'row', backgroundColor: C.primary, borderRadius: 6, padding: 16, gap: 12 },
  heroIcon: { width: 40, height: 40, borderRadius: 4, backgroundColor: C.accent, alignItems: 'center', justifyContent: 'center' },
  chip: { minHeight: 44, paddingHorizontal: 16, borderRadius: 999, borderWidth: 1, borderColor: C.outlineVariant,
          backgroundColor: C.surfaceLowest, alignItems: 'center', justifyContent: 'center' },
  input: { flex: 1, backgroundColor: C.surfaceLowest, borderRadius: 999, borderWidth: 1, borderColor: C.outlineVariant,
           paddingHorizontal: 14, minHeight: 44, fontSize: 12, color: C.onSurface },
  connectBtn: { borderRadius: 6, paddingHorizontal: 16, minHeight: 44, alignItems: 'center', justifyContent: 'center' },
  linkBtn: { alignSelf: 'flex-start' },
  banner: { flexDirection: 'row', gap: 8, alignItems: 'center', backgroundColor: C.error, borderRadius: 6, padding: 12 },
  alertCard: { backgroundColor: C.surfaceLowest, borderWidth: 1, borderColor: C.outlineVariant, borderRadius: 6, padding: 16, gap: 12 },
  badge: { flexDirection: 'row', alignItems: 'center', gap: 4, borderRadius: 999, paddingHorizontal: 8, paddingVertical: 4 },
  statsRow: { flexDirection: 'row', gap: 8, backgroundColor: C.surfaceLow, borderRadius: 6, padding: 12 },
  decideBtn: { minHeight: 48, borderRadius: 6, backgroundColor: C.primary, alignItems: 'center', justifyContent: 'center', paddingHorizontal: 16 },
  empty: { backgroundColor: C.surfaceLowest, borderWidth: 1, borderColor: C.outlineVariant, borderRadius: 6, padding: 16, gap: 4 },
});
