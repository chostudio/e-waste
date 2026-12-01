import { useEffect, useRef } from 'react';
import { Pressable, ScrollView, StyleSheet, Text, View } from 'react-native';
import { steps } from '../data/demo';
import { colors, radius } from '../theme';

const PHASES: { key: 'teardown' | 'build'; label: string }[] = [
  { key: 'teardown', label: 'Take it apart' },
  { key: 'build', label: 'Build the clock' },
];

export function StepList({ current, onSelect, compact }: { current: number; onSelect: (i: number) => void; compact?: boolean }) {
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  const scroll = useRef<any>(null);
  const groupY = useRef<Record<string, number>>({});
  const rowY = useRef<Record<number, number>>({});

  // Keep the current step in view when it changes from the viewer, the buttons or the keyboard.
  useEffect(() => {
    const y = (groupY.current[steps[current].phase] ?? 0) + (rowY.current[current] ?? 0);
    scroll.current?.scrollTo({ y: Math.max(0, y - 90), animated: true });
  }, [current]);

  return (
    <ScrollView ref={scroll} contentContainerStyle={styles.content} showsVerticalScrollIndicator={false}>
      {PHASES.map((phase) => (
        <View key={phase.key} style={styles.group} onLayout={(e) => (groupY.current[phase.key] = e.nativeEvent.layout.y)}>
          <Text style={styles.groupTitle}>{phase.label}</Text>
          {steps.map((s, i) =>
            s.phase !== phase.key ? null : (
              <Pressable
                key={s.id}
                accessibilityRole="button"
                accessibilityState={{ selected: i === current }}
                onLayout={(e) => (rowY.current[i] = e.nativeEvent.layout.y)}
                onPress={() => onSelect(i)}
                style={({ pressed }) => [styles.row, compact && { borderRadius: 8 }, i === current && styles.rowActive, pressed && { opacity: 0.8 }]}>
                <View style={[styles.badge, i === current && styles.badgeActive]}>
                  <Text style={[styles.badgeText, i === current && styles.badgeTextActive]}>{s.n}</Text>
                </View>
                <Text style={[styles.title, i === current && styles.titleActive]} numberOfLines={2}>
                  {s.title}
                </Text>
              </Pressable>
            ),
          )}
        </View>
      ))}
    </ScrollView>
  );
}

const styles = StyleSheet.create({
  content: { paddingHorizontal: 12, paddingBottom: 16 },
  group: { marginBottom: 8 },
  groupTitle: {
    fontSize: 12,
    fontWeight: '700',
    letterSpacing: 0.6,
    textTransform: 'uppercase',
    color: colors.textMuted,
    paddingHorizontal: 8,
    paddingVertical: 10,
  },
  row: { flexDirection: 'row', alignItems: 'center', gap: 12, padding: 10, borderRadius: radius.md },
  rowActive: { backgroundColor: colors.accentSoft },
  badge: {
    width: 28,
    height: 28,
    borderRadius: 14,
    backgroundColor: colors.bg,
    alignItems: 'center',
    justifyContent: 'center',
  },
  badgeActive: { backgroundColor: colors.accent },
  badgeText: { fontSize: 13, fontWeight: '700', color: colors.textMuted },
  badgeTextActive: { color: '#FFFFFF' },
  title: { flex: 1, fontSize: 15, lineHeight: 20, color: colors.text },
  titleActive: { fontWeight: '600' },
});
