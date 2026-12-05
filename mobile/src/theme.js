// ElMwal design system — ported from the provided design (Figma export):
// deep-teal primary, Material-3 style containers, Inter/Jakarta type scale.
export const C = {
  primary: '#003441',
  onPrimary: '#FFFFFF',
  primaryContainer: '#0F4C5C',
  onPrimaryContainer: '#FFFFFF',
  inversePrimary: '#9ACEE1',
  secondaryContainer: '#CFE3EB',
  accent: '#E36414',
  onAccent: '#242424',
  error: '#BA1A1A',
  onError: '#FFFFFF',
  errorContainer: '#FFDAD6',
  onErrorContainer: '#93000A',
  warning: '#B45309',
  warningContainer: '#FEF3C7',
  onWarningContainer: '#78350F',
  success: '#166534',
  successContainer: '#DCFCE7',
  onSuccessContainer: '#14532D',
  surface: '#F4F6F8',
  surfaceLowest: '#FFFFFF',
  surfaceLow: '#F3F4F5',
  surfaceHigh: '#E7E8E9',
  onSurface: '#191C1D',
  onSurfaceVariant: '#40484B',
  outline: '#70787C',
  outlineVariant: '#C0C8CB',
};

export const tierColor = (tier) =>
  tier === 'alert' ? C.error : tier === 'watch' ? C.warning : C.success;

export const tierContainer = (tier) =>
  tier === 'alert'
    ? { bg: C.errorContainer, fg: C.onErrorContainer }
    : tier === 'watch'
      ? { bg: C.warningContainer, fg: C.onWarningContainer }
      : { bg: C.successContainer, fg: C.onSuccessContainer };

// type scale (matches the design tokens)
export const T = {
  display: { fontSize: 28, lineHeight: 34, fontWeight: '700' },
  headlineMd: { fontSize: 20, lineHeight: 26, fontWeight: '700' },
  titleLg: { fontSize: 17, lineHeight: 22, fontWeight: '700' },
  titleMd: { fontSize: 15, lineHeight: 20, fontWeight: '600' },
  bodyMd: { fontSize: 14, lineHeight: 20 },
  bodySm: { fontSize: 12, lineHeight: 16, fontWeight: '500' },
  labelLg: { fontSize: 14, lineHeight: 18, fontWeight: '600' },
  labelMd: { fontSize: 12, lineHeight: 16, fontWeight: '600' },
  labelSm: { fontSize: 11, lineHeight: 14, fontWeight: '600' },
  monoMd: { fontSize: 14, lineHeight: 18, fontWeight: '600' },
};
