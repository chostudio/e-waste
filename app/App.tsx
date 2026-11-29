import Slider from '@react-native-community/slider';
import * as Haptics from 'expo-haptics';
import { StatusBar } from 'expo-status-bar';
import { useCallback, useEffect, useRef, useState } from 'react';
import { Platform, Pressable, StyleSheet, Text, View, useWindowDimensions } from 'react-native';
import { SafeAreaProvider, SafeAreaView } from 'react-native-safe-area-context';
import { productName, steps } from './src/data/demo';
import { WIDE_BREAKPOINT, colors, radius, shadow } from './src/theme';
import { MenuButton, Pill } from './src/ui/Pill';
import { StepDetail } from './src/ui/StepDetail';
import { StepList } from './src/ui/StepList';
import { type Units, formatLength } from './src/viewer/rulers';
import { type Dimensions, ViewerCanvas } from './src/viewer/ViewerCanvas';

export default function App() {
  const { width, height } = useWindowDimensions();
  const wide = width >= WIDE_BREAKPOINT;

  const [current, setCurrent] = useState(0);
  const [replayKey, setReplayKey] = useState(0);
  const [resetKey, setResetKey] = useState(0);
  const [explode, setExplode] = useState(0);
  const [guides, setGuides] = useState(true);
  const [rulers, setRulers] = useState(false);
  const [units, setUnits] = useState<Units>('metric');
  const [viewOpen, setViewOpen] = useState(false); // phone: view options row under the title
  const [explodeShown, setExplodeShown] = useState(false); // phone: slider appears while zooming
  const hideTimer = useRef<ReturnType<typeof setTimeout> | null>(null);
  const sliding = useRef(false);
  const [dims, setDims] = useState<Dimensions | null>(null);
  const [listOpen, setListOpen] = useState(false); // mobile: step list replaces the detail card

  const select = useCallback((i: number) => {
    setCurrent(Math.max(0, Math.min(steps.length - 1, i)));
    setListOpen(false);
    if (Platform.OS !== 'web') Haptics.selectionAsync().catch(() => {});
  }, []);

  const scheduleHide = useCallback(() => {
    if (hideTimer.current) clearTimeout(hideTimer.current);
    hideTimer.current = setTimeout(() => {
      if (sliding.current) scheduleHide();
      else setExplodeShown(false);
    }, 2500);
  }, []);
  const onZoom = useCallback(() => {
    setExplodeShown(true);
    scheduleHide();
  }, [scheduleHide]);

  useEffect(() => {
    if (Platform.OS !== 'web') return;
    const onKey = (e: KeyboardEvent) => {
      if (e.key === 'ArrowRight' || e.key === 'ArrowDown') select(current + 1);
      if (e.key === 'ArrowLeft' || e.key === 'ArrowUp') select(current - 1);
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [current, select]);

  const onOff = (label: string, on: boolean) => `${label}: ${on ? 'on' : 'off'}`;
  const viewOptions = (style?: object) => (
    <>
      <Pill label={onOff('Guides', guides)} active={guides} onPress={() => setGuides((v) => !v)} style={style} />
      <Pill label={onOff('Rulers', rulers)} active={rulers} onPress={() => setRulers((v) => !v)} style={style} />
      {rulers && (
        <Pill
          label={`Units: ${units === 'metric' ? 'mm' : 'in'}  \u21C4`}
          onPress={() => setUnits((u) => (u === 'metric' ? 'imperial' : 'metric'))}
          style={style}
        />
      )}
      <Pill label="Reset view" onPress={() => setResetKey((k) => k + 1)} style={style} />
    </>
  );

  const cardRadius = wide ? radius.lg : 12;
  const showExplode = wide || explodeShown;

  const viewer = (
    <View style={[styles.viewerCard, { borderRadius: cardRadius }]}>
      <ViewerCanvas
        stepIndex={current}
        replayKey={replayKey}
        resetKey={resetKey}
        explode={explode}
        guides={guides}
        rulers={rulers}
        units={units}
        onZoom={onZoom}
        onDimensions={setDims}
      />
      {wide ? (
        <View style={styles.toolbar} pointerEvents="box-none">
          {viewOptions()}
        </View>
      ) : (
        <View style={styles.replay} pointerEvents="box-none">
          <Pill label="Replay" onPress={() => setReplayKey((k) => k + 1)} />
        </View>
      )}
      {wide && rulers && dims && (
        <View style={styles.legend} pointerEvents="none">
          <Text style={styles.legendText}>
            W {formatLength(dims.widthMm, units)} · D {formatLength(dims.depthMm, units)} · H {formatLength(dims.heightMm, units)}
          </Text>
        </View>
      )}
      {showExplode && (
        <View style={styles.explode}>
          <Text style={styles.explodeLabel}>Explode</Text>
          <Slider
            style={{ flex: 1, height: 28 }}
            minimumValue={0}
            maximumValue={1}
            value={explode}
            onValueChange={setExplode}
            onSlidingStart={() => {
              sliding.current = true;
            }}
            onSlidingComplete={() => {
              sliding.current = false;
              if (!wide) scheduleHide();
            }}
            minimumTrackTintColor={colors.accent}
            maximumTrackTintColor={colors.border}
            thumbTintColor={colors.accent}
          />
        </View>
      )}
    </View>
  );

  const detail = (
    <StepDetail
      current={current}
      onPrev={() => select(current - 1)}
      onNext={() => select(current + 1)}
      middle={
        wide
          ? { label: 'Replay', onPress: () => setReplayKey((k) => k + 1) }
          : { label: listOpen ? 'Close steps' : 'All steps', onPress: () => setListOpen((v) => !v) }
      }
      compact={!wide}
      listSlot={
        !wide && listOpen ? (
          <View style={{ height: Math.min(380, height * 0.45) }}>
            <StepList current={current} onSelect={select} compact />
          </View>
        ) : undefined
      }
      maxHeight={wide ? undefined : Math.max(140, height * 0.3)}
    />
  );

  return (
    <SafeAreaProvider>
      <SafeAreaView style={styles.root}>
        <StatusBar style="dark" />
        {wide ? (
          <View style={styles.wideRow}>
            <View style={[styles.card, styles.sidebar]}>
              <View style={styles.header}>
                <Text style={styles.brand}>e-waste</Text>
                <Text style={styles.subtitle}>{productName}</Text>
              </View>
              <View style={{ flex: 1 }}>
                <StepList current={current} onSelect={select} />
              </View>
              <View style={styles.sidebarDetail}>{detail}</View>
            </View>
            <View style={{ flex: 1 }}>{viewer}</View>
          </View>
        ) : (
          <View style={styles.narrow}>
            <View style={styles.narrowHeader}>
              <View style={{ flex: 1 }}>
                <Text style={styles.brand}>e-waste</Text>
                <Text style={styles.subtitle} numberOfLines={1}>
                  {productName}
                </Text>
              </View>
              <MenuButton active={viewOpen} onPress={() => setViewOpen((v) => !v)} />
            </View>
            <View style={{ flex: 1 }}>{viewer}</View>
            <View style={[styles.card, styles.sheet]}>{detail}</View>
            {viewOpen && (
              <>
                <Pressable accessibilityLabel="Close menu" style={styles.backdrop} onPress={() => setViewOpen(false)} />
                <View style={styles.popover}>{viewOptions({ alignSelf: 'stretch' })}</View>
              </>
            )}
          </View>
        )}
      </SafeAreaView>
    </SafeAreaProvider>
  );
}

const styles = StyleSheet.create({
  root: { flex: 1, backgroundColor: colors.bg },
  card: { backgroundColor: colors.surface, borderRadius: radius.lg, ...shadow },
  wideRow: { flex: 1, flexDirection: 'row', gap: 16, padding: 16 },
  sidebar: { width: 400, overflow: 'hidden' },
  sidebarDetail: { padding: 16, borderTopWidth: 1, borderTopColor: colors.border },
  header: { padding: 20, paddingBottom: 8 },
  brand: { fontSize: 22, fontWeight: '800', color: colors.text, letterSpacing: -0.3 },
  subtitle: { fontSize: 14, color: colors.textMuted, marginTop: 2 },
  narrow: { flex: 1, padding: 12, gap: 12 },
  narrowHeader: { paddingHorizontal: 8, paddingTop: 4, flexDirection: 'row', alignItems: 'center', gap: 8 },
  backdrop: { position: 'absolute', top: 0, left: 0, right: 0, bottom: 0 },
  popover: {
    position: 'absolute',
    top: 68,
    right: 12,
    width: 220,
    padding: 10,
    gap: 8,
    borderRadius: 12,
    backgroundColor: colors.surface,
    ...shadow,
  },
  replay: { position: 'absolute', top: 12, right: 12 },
  sheet: { padding: 16, borderRadius: 12 },
  viewerCard: { flex: 1, borderRadius: radius.lg, overflow: 'hidden', backgroundColor: colors.viewer, ...shadow },
  toolbar: { position: 'absolute', top: 14, left: 14, right: 14, flexDirection: 'row', gap: 8, flexWrap: 'wrap' },
  legend: {
    position: 'absolute',
    top: 58,
    left: 14,
    backgroundColor: 'rgba(255,255,255,0.94)',
    borderRadius: radius.pill,
    paddingHorizontal: 12,
    paddingVertical: 6,
  },
  legendText: { fontSize: 12, fontWeight: '600', color: colors.text },
  explode: {
    position: 'absolute',
    left: 14,
    right: 14,
    bottom: 14,
    flexDirection: 'row',
    alignItems: 'center',
    gap: 10,
    backgroundColor: 'rgba(255,255,255,0.94)',
    borderRadius: radius.pill,
    paddingHorizontal: 16,
    paddingVertical: 4,
    maxWidth: 420,
  },
  explodeLabel: { fontSize: 13, fontWeight: '600', color: colors.text },
});
