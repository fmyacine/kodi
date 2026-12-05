import React from 'react';
import { View, Text, ScrollView, TouchableOpacity, StyleSheet } from 'react-native';
import { C, T, tierColor, tierContainer } from '../theme';
import { useLive } from '../liveContext';

export default function Herd({ onOpenCow }) {
  const live = useLive();
  const cows = Object.values(live.cows).sort((a, b) => (b.p ?? 0) - (a.p ?? 0));

  if (!cows.length) {
    return (
      <ScrollView style={{ flex: 1, backgroundColor: C.surface }} contentContainerStyle={{ padding: 16 }}>
        <Text style={[T.titleMd, { color: C.onSurface }]}>Herd — live risk per cow</Text>
        <View style={s.empty}>
          <Text style={[T.bodyMd, { color: C.onSurfaceVariant }]}>
            no live data yet — connect on the Alerts tab (or run the offline replay).
          </Text>
        </View>
      </ScrollView>
    );
  }

  return (
    <ScrollView style={{ flex: 1, backgroundColor: C.surface }} contentContainerStyle={{ padding: 16, gap: 12 }}>
      <View style={{ flexDirection: 'row', justifyContent: 'space-between', alignItems: 'center' }}>
        <Text style={[T.titleMd, { color: C.onSurface }]}>Herd — live risk per cow</Text>
        <Text style={[T.bodySm, { color: C.onSurfaceVariant }]}>steps · heat · risk</Text>
      </View>
      <View style={s.grid}>
        {cows.map((c) => {
          const tc = tierContainer(c.tier);
          const risk = c.p == null ? '…' : c.p.toFixed(2);
          return (
            <TouchableOpacity key={c.id} style={[s.card, { borderTopColor: tierColor(c.tier) }]}
              onPress={() => onOpenCow(c.id)}>
              <View style={{ flexDirection: 'row', justifyContent: 'space-between', alignItems: 'center' }}>
                <Text style={[T.titleMd, { color: C.onSurface }]}>#C-{String(c.id).padStart(3, '0')}</Text>
                <View style={[s.badge, { backgroundColor: tc.bg }]}>
                  <Text style={[T.labelSm, { color: tc.fg }]}>{c.tier}</Text>
                </View>
              </View>
              <Text style={[T.monoMd, { color: C.onSurface }]}>🌡 {c.t}°C   👟 {c.s}</Text>
              <View style={s.riskTrack}>
                <View style={[s.riskFill, { width: `${Math.round((c.p ?? 0) * 100)}%`,
                                            backgroundColor: tierColor(c.tier) }]} />
              </View>
              <Text style={[T.labelSm, { color: C.onSurfaceVariant }]}>risk {risk}</Text>
            </TouchableOpacity>
          );
        })}
      </View>
    </ScrollView>
  );
}

const s = StyleSheet.create({
  grid: { flexDirection: 'row', flexWrap: 'wrap', gap: 8 },
  card: { width: '48%', flexGrow: 1, backgroundColor: C.surfaceLowest, borderRadius: 6,
          borderWidth: 1, borderColor: C.outlineVariant, borderTopWidth: 3, padding: 12, gap: 4 },
  badge: { alignSelf: 'flex-start', borderRadius: 999, paddingHorizontal: 8, paddingVertical: 2 },
  riskTrack: { height: 8, borderRadius: 4, backgroundColor: C.surfaceHigh, overflow: 'hidden', marginTop: 4 },
  riskFill: { height: 8, borderRadius: 4 },
  empty: { backgroundColor: C.surfaceLowest, borderWidth: 1, borderColor: C.outlineVariant, borderRadius: 6, padding: 16, marginTop: 12 },
});
