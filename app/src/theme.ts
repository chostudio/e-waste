export const colors = {
  bg: '#F4F6F9',
  surface: '#FFFFFF',
  text: '#101828',
  textMuted: '#667085',
  border: '#E6E9EF',
  accent: '#2F6BFF',
  accentSoft: '#EAF0FF',
  warnBg: '#FFF6E5',
  warnText: '#8A5A00',
  // Viewer background: soft slate, deliberately not black.
  viewer: '#363C47',
  viewerGrid: '#5A6270',
  viewerGridStrong: '#7B8494',
} as const;

export const radius = { sm: 10, md: 16, lg: 24, pill: 999 } as const;

export const shadow = {
  shadowColor: '#101828',
  shadowOpacity: 0.08,
  shadowRadius: 24,
  shadowOffset: { width: 0, height: 8 },
  elevation: 4,
} as const;

export const WIDE_BREAKPOINT = 900;
