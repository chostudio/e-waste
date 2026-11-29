import type { ReactNode } from 'react';
import { ScrollView, StyleSheet, Text, View } from 'react-native';
import { steps } from '../data/demo';
import { colors, radius } from '../theme';
import { Pill, Tag } from './Pill';

const pretty = (id: string) => id.replace(/^inv_/, '').replace(/_/g, ' ');

export function StepDetail({ current, onPrev, onNext, middle, compact, listSlot, maxHeight }: {
  current: number;
  onPrev: () => void;
  onNext: () => void;
  middle: { label: string; onPress: () => void }; // desktop: Replay; phone: All steps
  compact?: boolean; // phone: squarer boxes
  listSlot?: ReactNode; // phone: replaces the step text while the full list is open
  maxHeight?: number;
}) {
  const s = steps[current];
  return (
    <View style={styles.wrap}>
      <View style={styles.progress}>
        <View style={[styles.progressFill, { width: `${((current + 1) / steps.length) * 100}%` }]} />
      </View>
      {listSlot ? (
        listSlot
      ) : (
      <ScrollView style={maxHeight ? { maxHeight } : undefined} showsVerticalScrollIndicator={false}>
        <Text style={styles.kicker}>
          {s.phase === 'teardown' ? 'Take apart' : 'Build'} · Step {s.n} of {steps.length}
        </Text>
        <Text style={styles.title}>{s.title}</Text>
        <Text style={styles.body}>{s.instruction}</Text>
        <View style={styles.tags}>
          <Tag label={s.action} />
          {s.tool ? <Tag label={`Tool: ${pretty(s.tool)}`} /> : null}
          {s.fasteners ? <Tag label={`${s.fasteners} fastener${s.fasteners > 1 ? 's' : ''}`} /> : null}
          {s.parts.map((p) => (
            <Tag key={p} label={pretty(p)} />
          ))}
        </View>
        {s.warnings.map((w) => (
          <View key={w} style={[styles.warn, compact && { borderRadius: 8 }]}>
            <Text style={styles.warnText}>{w}</Text>
          </View>
        ))}
      </ScrollView>
      )}
      <View style={styles.nav}>
        <Pill label="Back" onPress={onPrev} style={[styles.navBtn, current === 0 && styles.disabled]} />
        <Pill label={middle.label} onPress={middle.onPress} style={styles.navBtn} />
        <Pill label={current === steps.length - 1 ? 'Done' : 'Next step'} tone="accent" onPress={onNext} style={styles.navBtn} />
      </View>
    </View>
  );
}

const styles = StyleSheet.create({
  wrap: { gap: 10 },
  progress: { height: 4, borderRadius: 2, backgroundColor: colors.bg, overflow: 'hidden' },
  progressFill: { height: 4, borderRadius: 2, backgroundColor: colors.accent },
  kicker: { fontSize: 12, fontWeight: '700', letterSpacing: 0.5, textTransform: 'uppercase', color: colors.accent },
  title: { fontSize: 20, lineHeight: 26, fontWeight: '700', color: colors.text, marginTop: 4 },
  body: { fontSize: 15, lineHeight: 22, color: colors.text, marginTop: 8 },
  tags: { flexDirection: 'row', flexWrap: 'wrap', gap: 6, marginTop: 12 },
  warn: { backgroundColor: colors.warnBg, borderRadius: radius.md, padding: 12, marginTop: 12 },
  warnText: { fontSize: 13, lineHeight: 19, color: colors.warnText },
  nav: { flexDirection: 'row', gap: 8, alignItems: 'center' },
  navBtn: { flex: 1 },
  disabled: { opacity: 0.4 },
});
