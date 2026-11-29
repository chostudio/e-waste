import { Pressable, StyleSheet, Text, type ViewStyle } from 'react-native';
import { colors, radius } from '../theme';

export function Pill({ label, active, onPress, style, tone = 'light' }: {
  label: string;
  active?: boolean;
  onPress?: () => void;
  style?: ViewStyle;
  tone?: 'light' | 'accent';
}) {
  const accent = tone === 'accent';
  return (
    <Pressable
      accessibilityRole="button"
      accessibilityState={{ selected: !!active }}
      onPress={onPress}
      style={({ pressed }) => [
        styles.pill,
        active && styles.active,
        accent && styles.accent,
        pressed && { opacity: 0.75 },
        style,
      ]}>
      <Text style={[styles.text, active && styles.activeText, accent && styles.accentText]}>{label}</Text>
    </Pressable>
  );
}

export function Tag({ label }: { label: string }) {
  return (
    <Text style={styles.tag} numberOfLines={1}>
      {label}
    </Text>
  );
}

const styles = StyleSheet.create({
  pill: {
    paddingHorizontal: 14,
    paddingVertical: 8,
    borderRadius: radius.pill,
    backgroundColor: 'rgba(255,255,255,0.94)',
    borderWidth: 1,
    borderColor: colors.border,
  },
  active: { backgroundColor: colors.accentSoft, borderColor: colors.accent },
  accent: { backgroundColor: colors.accent, borderColor: colors.accent },
  text: { fontSize: 13, fontWeight: '600', color: colors.text },
  activeText: { color: colors.accent },
  accentText: { color: '#FFFFFF' },
  tag: {
    fontSize: 12,
    fontWeight: '600',
    color: colors.textMuted,
    backgroundColor: colors.bg,
    paddingHorizontal: 10,
    paddingVertical: 4,
    borderRadius: radius.pill,
    overflow: 'hidden',
  },
});
