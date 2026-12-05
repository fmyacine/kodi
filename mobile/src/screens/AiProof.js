import React from 'react';
import { View, Text, ScrollView, StyleSheet } from 'react-native';
import { C, T } from '../theme';
import { DATA } from '../data';

export default function AiProof() {
  const cmp = DATA.comparison;
  const ms = DATA.model_stats;
  const s1 = DATA.stage1;
  const best = Math.max(...s1.table.map((r) => r.macro_f1));
  const centroid = s1.table.find((r) => r.method === 'nearest_centroid')?.macro_f1 ?? 0;
  const majority = s1.table.find((r) => r.method === 'majority')?.macro_f1 ?? 0;

  return (
    <ScrollView style={{ flex: 1, backgroundColor: C.surface }} contentContainerStyle={{ padding: 16, gap: 12 }}>
      <Text style={[T.titleMd, { color: C.onSurface }]}>AI Proof — model vs simple rules</Text>

      <View style={s.tableCard}>
        <View style={[s.row, s.head]}>
          <Text style={[s.th, { flex: 1.6 }]}>method</Text>
          <Text style={s.th}>F1</Text>
          <Text style={s.th}>P</Text>
          <Text style={[s.th, { flex: 1.3 }]}>false alarms /100d</Text>
          <Text style={s.th}>caught</Text>
          <Text style={[s.th, { flex: 1.2 }]}>ahead</Text>
        </View>
        {cmp.methods.map((k, i) => {
          const model = k === 'model';
          const em = DATA.stage1 ? null : null; // event metrics come from comparison
          return (
            <View key={k} style={[s.row, model && { backgroundColor: C.successContainer }]}>
              <Text style={[s.td, { flex: 1.6, fontWeight: model ? '700' : '400' }]}>
                {model ? 'ElMwal model' : cmp.labels[i]}
              </Text>
              <Text style={[s.td, { fontWeight: model ? '700' : '400' }]}>{cmp.f1[i].toFixed(2)}</Text>
              <Text style={s.td}>{cmp.precision[i].toFixed(2)}</Text>
              <Text style={[s.td, { flex: 1.3 }]}>{cmp.false_alarms[i]}</Text>
              <Text style={s.td}>{cmp.detected[i]}</Text>
              <Text style={[s.td, { flex: 1.2 }]}>{cmp.days_ahead[i]} d</Text>
            </View>
          );
        })}
      </View>
      <Text style={[T.bodySm, { color: C.onSurfaceVariant }]}>
        out-of-fold, GroupKFold by animal · thresholds tuned on train folds only · ROC-AUC {ms.auc.toFixed(2)}
      </Text>

      <View style={s.note}>
        <Text style={[T.titleMd, { color: C.success }]}>Validated on REAL cows</Text>
        <Text style={[T.bodyMd, { color: C.onSurfaceVariant }]}>
          public collar dataset ({s1.n_cows} real cows, {s1.n_windows} labeled windows, 10 Hz).
          leave-one-cow-out macro F1 {best.toFixed(2)} vs {centroid.toFixed(2)} centroid, {majority.toFixed(2)} majority —
          the model only predicts cows it never saw.
        </Text>
      </View>

      <View style={s.note}>
        <Text style={[T.titleMd, { color: C.onSurface }]}>Why the AI wins</Text>
        <Text style={[T.bodyMd, { color: C.onSurfaceVariant }]}>
          the activity rule finds illness earliest but cries wolf 120×/100 cow-days — farmers turn alerts off.
          the temp rule is too late. the model combines both signals per cow: half the false alarms,
          ~15 h more lead, and it fires before clinical signs on the most severe cases.
        </Text>
      </View>

      <View style={s.note}>
        <Text style={[T.titleMd, { color: C.onSurface }]}>What the numbers assume</Text>
        <Text style={[T.bodyMd, { color: C.onSurfaceVariant }]}>
          all herd data is simulated (tags every 4 h, activity drops 12–48 h before clinical onset,
          farmer notices 24–72 h after). milk value: 18 L/day × 75 DZD/L. the model only says
          "check this cow" — a human decides every action.
        </Text>
      </View>
    </ScrollView>
  );
}

const s = StyleSheet.create({
  tableCard: { backgroundColor: C.surfaceLowest, borderWidth: 1, borderColor: C.outlineVariant, borderRadius: 6, overflow: 'hidden' },
  row: { flexDirection: 'row', gap: 6, paddingHorizontal: 8, paddingVertical: 8, borderBottomWidth: 1, borderBottomColor: C.outlineVariant },
  head: { backgroundColor: C.surfaceLow },
  th: { flex: 1, fontSize: 10, fontWeight: '600', color: C.onSurfaceVariant, textAlign: 'right' },
  td: { flex: 1, fontSize: 11, color: C.onSurface, textAlign: 'right' },
  note: { backgroundColor: C.surfaceLowest, borderWidth: 1, borderColor: C.outlineVariant, borderRadius: 6, padding: 16, gap: 4 },
});
