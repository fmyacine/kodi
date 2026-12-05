import React from 'react';
import { View, Text } from 'react-native';
import Svg, { Path, Line, Rect, Circle, Text as SvgText } from 'react-native-svg';
import { C } from './theme';

const W = 360;
const H = 150;
const PAD = { l: 34, r: 8, t: 10, b: 18 };

/**
 * Minimal dependency-free SVG chart.
 * props:
 *  lines:   [{ data: [{x,y}], color, width, fill? }]
 *  hlines:  [{ y, color, dash, label }]
 *  vlines:  [{ x, color, dash, label }]
 *  zones:   [{ x0, x1, color }]
 *  marks:   [{ x, y, color, shape: 'dot'|'star'|'tri' }]
 *  title, yLabel
 */
export function LineChart({ lines, hlines = [], vlines = [], zones = [], marks = [], title, yLabel }) {
  const xs = lines.flatMap((l) => l.data.map((d) => d.x));
  const ys = lines.flatMap((l) => l.data.map((d) => d.y));
  if (!xs.length) return null;
  const x0 = Math.min(...xs), x1 = Math.max(...xs);
  const y0 = Math.min(...ys, ...hlines.map((h) => h.y));
  const y1 = Math.max(...ys, ...hlines.map((h) => h.y));
  const span = (y1 - y0) || 1;
  const X = (x) => PAD.l + ((x - x0) / (x1 - x0)) * (W - PAD.l - PAD.r);
  const Y = (y) => PAD.t + (1 - (y - y0) / span) * (H - PAD.t - PAD.b);

  const path = (data) =>
    data.map((d, i) => `${i === 0 ? 'M' : 'L'}${X(d.x).toFixed(1)},${Y(d.y).toFixed(1)}`).join(' ');

  return (
    <View style={{ backgroundColor: C.surfaceLowest, borderRadius: 12, padding: 10, marginBottom: 10 }}>
      {!!title && <Text style={{ fontWeight: '700', color: C.onSurface, marginBottom: 4 }}>{title}</Text>}
      <Svg width="100%" height={H + 8} viewBox={`0 0 ${W} ${H + 8}`}>
        {zones.map((z, i) => (
          <Rect key={i} x={X(z.x0)} width={X(z.x1) - X(z.x0)} y={PAD.t}
                height={H - PAD.t - PAD.b} fill={z.color} opacity={0.16} />
        ))}
        {hlines.map((h, i) => (
          <Line key={i} x1={PAD.l} x2={W - PAD.r} y1={Y(h.y)} y2={Y(h.y)}
                stroke={h.color} strokeWidth={1} strokeDasharray={h.dash || '4,4'} />
        ))}
        {vlines.map((v, i) => (
          <Line key={i} x1={X(v.x)} x2={X(v.x)} y1={PAD.t} y2={H - PAD.b}
                stroke={v.color} strokeWidth={1.2} strokeDasharray={v.dash || '3,3'} />
        ))}
        {lines.map((l, i) => (
          <Path key={i} d={path(l.data)} fill="none" stroke={l.color}
                strokeWidth={l.width || 1.6} strokeLinejoin="round" />
        ))}
        {marks.map((m, i) => (
          <Circle key={i} cx={X(m.x)} cy={Y(m.y)} r={m.shape === 'star' ? 4 : 3}
                  fill={m.color} stroke="#fff" strokeWidth={0.6} />
        ))}
        {/* y labels */}
        {[0.25, 0.75].map((f) => (
          <SvgText key={f} x={2} y={Y(y0 + span * f) + 3} fontSize={8} fill={C.onSurfaceVariant}>
            {(y0 + span * f).toFixed(1)}
          </SvgText>
        ))}
        {!!yLabel && <SvgText x={2} y={PAD.t + 6} fontSize={7} fill={C.onSurfaceVariant}>{yLabel}</SvgText>}
        {/* x labels: first / mid / last */}
        {[x0, (x0 + x1) / 2, x1].map((xv, i) => (
          <SvgText key={i} x={Math.min(Math.max(X(xv) - 12, 2), W - 34)}
                   y={H + 2} fontSize={8} fill={C.onSurfaceVariant}>
            {xv.toFixed(0)}d
          </SvgText>
        ))}
      </Svg>
      {/* legend */}
      <View style={{ flexDirection: 'row', flexWrap: 'wrap', marginTop: 2 }}>
        {vlines.map((v, i) => (
          <View key={i} style={{ flexDirection: 'row', alignItems: 'center', marginRight: 10 }}>
            <View style={{ width: 10, height: 2, backgroundColor: v.color, marginRight: 4 }} />
            <Text style={{ fontSize: 9, color: C.onSurfaceVariant }}>{v.label}</Text>
          </View>
        ))}
        {hlines.map((h, i) => (
          <View key={i} style={{ flexDirection: 'row', alignItems: 'center', marginRight: 10 }}>
            <View style={{ width: 10, height: 1, backgroundColor: h.color, marginRight: 4 }} />
            <Text style={{ fontSize: 9, color: C.onSurfaceVariant }}>{h.label}</Text>
          </View>
        ))}
      </View>
    </View>
  );
}
