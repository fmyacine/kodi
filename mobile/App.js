import React, { useState } from 'react';
import { View, Text, TouchableOpacity, StyleSheet, StatusBar } from 'react-native';
import { MaterialIcons } from '@expo/vector-icons';
import { LiveProvider, useLive } from './src/liveContext';
import Alerts from './src/screens/Alerts';
import Herd from './src/screens/Herd';
import AiProof from './src/screens/AiProof';
import CowDetail from './src/screens/CowDetail';
import { C, T } from './src/theme';

const TABS = [
  { key: 'alerts', label: 'Alerts', icon: 'notifications-active' },
  { key: 'herd', label: 'Herd', icon: 'monitor-heart' },
  { key: 'ai', label: 'AI Proof', icon: 'verified-user' },
];

function Shell() {
  const [tab, setTab] = useState('alerts');
  const [cow, setCow] = useState(null);
  const live = useLive();
  const secs = live.lastMsgAt ? Math.round((Date.now() - live.lastMsgAt) / 1000) : null;
  const connected = live.mode === 'server' && Object.keys(live.cows).length > 0;

  if (cow !== null) {
    return <CowDetail id={cow} onBack={() => setCow(null)} />;
  }

  return (
    <View style={{ flex: 1, backgroundColor: C.surface, paddingTop: 34 }}>
      <StatusBar barStyle="dark-content" />
      {/* top app header (design) */}
      <View style={s.header}>
        <View style={{ flexDirection: 'row', alignItems: 'center', gap: 8 }}>
          <MaterialIcons name="monitoring" size={28} color={C.primary} />
          <Text style={[T.headlineMd, { color: C.onSurface }]}>ElMwal</Text>
          <Text style={[T.labelSm, { color: C.onSurfaceVariant, marginLeft: 'auto' }]}>
            sim-day {live.day.toFixed(1)}
          </Text>
        </View>
        <View style={{ flexDirection: 'row', alignItems: 'center', justifyContent: 'space-between' }}>
          <Text style={[T.titleMd, { color: C.onSurface }]}>Ferme El-Baraka</Text>
          <View style={s.gwBadge}>
            <View style={{ width: 8, height: 8, borderRadius: 4, backgroundColor: connected ? C.success : C.warning }} />
            <Text style={[T.labelSm, { color: C.onSuccessContainer }]}>
              {connected ? `Gateway Online${secs != null && secs < 6 ? ` • ${secs}s ago` : ''}` : 'Gateway Offline'}
            </Text>
          </View>
        </View>
      </View>

      {/* content */}
      <View style={{ flex: 1 }}>
        {tab === 'alerts' && <Alerts />}
        {tab === 'herd' && <Herd onOpenCow={setCow} />}
        {tab === 'ai' && <AiProof />}
      </View>

      {/* bottom navigation (design) */}
      <View style={s.tabbar}>
        {TABS.map((t) => {
          const active = tab === t.key;
          return (
            <TouchableOpacity key={t.key}
              style={[s.tab, active && { backgroundColor: 'rgba(207,227,235,0.4)', borderRadius: 6 }]}
              onPress={() => setTab(t.key)}>
              <MaterialIcons name={t.icon} size={22} color={active ? C.primary : C.onSurfaceVariant} />
              <Text style={[T.labelMd, { color: active ? C.primary : C.onSurfaceVariant }]}>{t.label}</Text>
            </TouchableOpacity>
          );
        })}
      </View>
    </View>
  );
}

export default function App() {
  return (
    <LiveProvider>
      <Shell />
    </LiveProvider>
  );
}

const s = StyleSheet.create({
  header: { backgroundColor: C.surfaceLowest, borderBottomWidth: 1, borderBottomColor: C.outlineVariant,
            paddingHorizontal: 16, paddingVertical: 12, gap: 8 },
  gwBadge: { flexDirection: 'row', alignItems: 'center', gap: 4, backgroundColor: C.successContainer,
             borderRadius: 999, paddingHorizontal: 8, paddingVertical: 4 },
  tabbar: { flexDirection: 'row', backgroundColor: C.surfaceLowest, borderTopWidth: 1,
            borderTopColor: C.outlineVariant, paddingHorizontal: 8, paddingVertical: 4 },
  tab: { flex: 1, alignItems: 'center', justifyContent: 'center', gap: 4, minHeight: 56 },
});
