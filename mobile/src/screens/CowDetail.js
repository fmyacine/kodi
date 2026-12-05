import React from 'react';
import { View, Text, ScrollView, TouchableOpacity, StyleSheet } from 'react-native';
import { MaterialIcons } from '@expo/vector-icons';
import { C, T, tierColor, tierContainer } from '../theme';
import { LineChart } from '../Chart';
import { cowById, eventOf } from '../data';

export default function CowDetail({ id, onBack }) {
  const cow = cowById(id);
  const ev = eventOf(id);
  if (!cow) return null;
  const ser = cow.series;
  const last = ser[ser.length - 1];
  const tier = last.f ? 'alert' : last.w ? 'watch' : 'ok';
  const tc = tierContainer(tier);

  const tempData = ser.map((d) => ({ x: d.h, y: d.t }));
  const stepsData = ser.map((d) => ({ x: d.h, y: d.s }));
  const riskData = ser.map((d) => ({ x: d.h, y: d.p }));
  const marks = [];
  const vlines = [];
  const zones = [];
  ser.forEach((d) => {
    if (d.f) marks.push({ x: d.h, y: d.t, color: C.success, shape: 'star' });
    else if (d.tr) marks.push({ x: d.h, y: d.t - 0.06, color: C.outline, shape: 'dot' });
  });
  if (ev) {
    zones.push({ x0: ev.pre, x1: ev.end, color: C.warning });
    vlines.push({ x: ev.t0, color: '#e67e22', dash: '5,3', label: 'clinical onset' });
    vlines.push({ x: ev.notice, color: '#7d3c98', dash: '2,3', label: 'farmer would notice' });
  }

  return (
    <ScrollView style={{ flex: 1, backgroundColor: C.surface, paddingTop: 34 }} contentContainerStyle={{ padding: 16 }}>
      <View style={{ flexDirection: 'row', alignItems: 'center', gap: 8, marginBottom: 8 }}>
        <TouchableOpacity onPress={onBack} style={{ paddingRight: 8 }}>
          <MaterialIcons name="arrow-back" size={22} color={C.primary} />
        </TouchableOpacity>
        <Text style={[T.headlineMd, { color: C.onSurface }]}>#C-{String(id).padStart(3, '0')}</Text>
        <View style={[s.badge, { backgroundColor: tc.bg, marginLeft: 'auto' }]}>
          <Text style={[T.labelSm, { color: tc.fg }]}>{tier.toUpperCase()}</Text>
        </View>
      </View>
      <Text style={[T.bodyMd, { color: C.onSurfaceVariant, marginBottom: 12 }]}>
        risk {(last.p * 100).toFixed(0)}% · temp {last.t}°C · {last.s} steps/4h · day {last.h}
      </Text>

      <LineChart title="body temperature (°C)" lines={[{ data: tempData, color: C.error }]}
                 hlines={[{ y: 39.5, color: C.error, dash: '4,4', label: '39.5° fever line' }]}
                 vlines={vlines} zones={zones} marks={marks} />
      <Text style={s.legend}>★ = ElMwal alert · ● = temp-rule flag · shaded = true illness window (the model never sees it)</Text>

      <LineChart title="activity (steps / 4 h)" lines={[{ data: stepsData, color: '#2471a3' }]}
                 vlines={vlines} zones={zones} />

      <LineChart title="illness risk (probability of sick within 12 h)" lines={[{ data: riskData, color: C.primary }]}
                 hlines={[{ y: 0.48, color: C.error, dash: '4,4', label: 'alert' },
                          { y: 0.34, color: C.warning, dash: '4,4', label: 'watch' }]}
                 vlines={vlines} />

      {ev && (
        <View style={s.note}>
          <Text style={[T.titleMd, { color: C.primary }]}>why the alert fires early</Text>
          <Text style={[T.bodyMd, { color: C.onSurface, marginTop: 4 }]}>
            the model watches this cow's <Text style={{ fontWeight: '700' }}>own</Text> normal: her
            temperature and steps compared to her last few days. illness starts with small
            changes (quieter, slightly warmer) days before fever — the model catches the
            combination, the thermometer alone catches only the fever.
          </Text>
        </View>
      )}
    </ScrollView>
  );
}

const s = StyleSheet.create({
  badge: { borderRadius: 999, paddingHorizontal: 10, paddingVertical: 4 },
  legend: { fontSize: 10, color: C.onSurfaceVariant, marginBottom: 10 },
  note: { backgroundColor: C.surfaceLowest, borderWidth: 1, borderColor: C.outlineVariant, borderRadius: 6, padding: 16, marginTop: 4 },
});
