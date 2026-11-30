import { Canvas, useFrame, useThree } from '@react-three/fiber';
import { Suspense, useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { PanResponder, Platform, StyleSheet, Text, View } from 'react-native';
import * as THREE from 'three';
import { steps } from '../data/demo';
import { colors } from '../theme';
import { CameraRig } from './CameraRig';
import { Guides } from './Guides';
import { DEFAULT_ORBIT, type Orbit, clampOrbit, orbitFromLookAt } from './math';
import { ModelScene, type Playback } from './ModelScene';
import { type Anchor, type Units, buildRulers } from './rulers';

export interface Dimensions {
  widthMm: number;
  depthMm: number;
  heightMm: number;
}

interface Props {
  stepIndex: number;
  replayKey: number; // bump to replay the current step
  resetKey: number; // bump to return to the default camera
  explode: number;
  guides: boolean;
  rulers: boolean;
  units: Units;
  onZoom?: () => void; // fires on every zoom gesture (pinch or wheel)
  onDimensions?: (d: Dimensions) => void;
}

interface ScreenLabel {
  key: string;
  text: string;
  x: number;
  y: number;
  strong?: boolean;
}

/** Projects the ruler label anchors to screen pixels (about 20 times a second) so React Native text can sit on the 3D ruler. */
function LabelProjector({ anchors, onLabels }: { anchors: Anchor[]; onLabels: (l: ScreenLabel[]) => void }) {
  const camera = useThree((s) => s.camera);
  const size = useThree((s) => s.size);
  const acc = useRef(0);
  const v = useRef(new THREE.Vector3());
  useFrame((_, dt) => {
    acc.current += dt;
    if (acc.current < 0.05) return;
    acc.current = 0;
    const out: ScreenLabel[] = [];
    for (const a of anchors) {
      v.current.copy(a.pos).project(camera);
      if (v.current.z > 1) continue; // behind the camera
      out.push({ key: a.key, text: a.text, strong: a.strong, x: Math.round(Math.min(size.width - 36, Math.max(36, (v.current.x * 0.5 + 0.5) * size.width))), y: Math.round(Math.min(size.height - 12, Math.max(12, (-v.current.y * 0.5 + 0.5) * size.height))) });
    }
    onLabels(out);
  });
  return null;
}

const touchDistance = (touches: { pageX: number; pageY: number }[]) =>
  Math.hypot(touches[0].pageX - touches[1].pageX, touches[0].pageY - touches[1].pageY);

export function ViewerCanvas({ stepIndex, replayKey, resetKey, explode, guides, rulers, units, onZoom, onDimensions }: Props) {
  const goal = useRef<Orbit>({ ...DEFAULT_ORBIT, target: DEFAULT_ORBIT.target.clone() });
  const playback = useRef<Playback>({ step: stepIndex, startedAt: Number.NaN, explode });
  const [box, setBox] = useState<THREE.Box3 | null>(null);
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  const host = useRef<any>(null);
  const [labels, setLabels] = useState<ScreenLabel[]>([]);
  const ruler = useMemo(() => (rulers && box ? buildRulers(box, units) : null), [rulers, box, units]);
  useEffect(() => {
    if (!ruler) setLabels([]);
  }, [ruler]);

  // Step changes snap the playback to that step and fly the camera to its preset.
  useEffect(() => {
    playback.current.step = stepIndex;
    playback.current.startedAt = Number.NaN;
    const cam = steps[stepIndex]?.camera;
    if (cam) goal.current = orbitFromLookAt(cam.position, cam.target);
  }, [stepIndex, replayKey]);

  useEffect(() => {
    playback.current.explode = explode;
  }, [explode]);

  useEffect(() => {
    goal.current = { ...DEFAULT_ORBIT, target: DEFAULT_ORBIT.target.clone() };
  }, [resetKey]);

  const handleBounds = useCallback(
    (b: THREE.Box3) => {
      setBox(b);
      onDimensions?.({
        widthMm: Math.round((b.max.x - b.min.x) * 1000),
        depthMm: Math.round((b.max.z - b.min.z) * 1000),
        heightMm: Math.round((b.max.y - b.min.y) * 1000),
      });
    },
    [onDimensions],
  );

  const zoomBy = useCallback((factor: number) => {
    goal.current = clampOrbit({ ...goal.current, radius: goal.current.radius * factor });
    onZoom?.();
  }, [onZoom]);

  // One finger / mouse drag orbits, two fingers pinch to zoom, wheel zooms on the web.
  const pan = useMemo(() => {
    let last = { dx: 0, dy: 0 };
    let pinch = 0;
    return PanResponder.create({
      onStartShouldSetPanResponder: () => true,
      onMoveShouldSetPanResponder: () => true,
      onPanResponderGrant: () => {
        last = { dx: 0, dy: 0 };
        pinch = 0;
      },
      onPanResponderMove: (evt, g) => {
        const touches = evt.nativeEvent.touches as unknown as { pageX: number; pageY: number }[];
        if (touches && touches.length >= 2) {
          const d = touchDistance(touches);
          if (pinch > 0) zoomBy(pinch / d);
          pinch = d;
          last = { dx: g.dx, dy: g.dy };
          return;
        }
        pinch = 0;
        const g0 = goal.current;
        goal.current = clampOrbit({ ...g0, azimuth: g0.azimuth - (g.dx - last.dx) * 0.008, polar: g0.polar - (g.dy - last.dy) * 0.008 });
        last = { dx: g.dx, dy: g.dy };
      },
    });
  }, [zoomBy]);

  useEffect(() => {
    if (Platform.OS !== 'web') return;
    const el = host.current as unknown as HTMLElement | null;
    if (!el) return;
    const onWheel = (e: WheelEvent) => {
      e.preventDefault();
      zoomBy(Math.exp(e.deltaY * (e.ctrlKey ? 0.01 : 0.0015)));
    };
    el.addEventListener('wheel', onWheel, { passive: false });
    return () => el.removeEventListener('wheel', onWheel);
  }, [zoomBy]);

  return (
    <View ref={host} style={styles.fill} {...pan.panHandlers}>
      <View style={styles.fill} pointerEvents="none">
        <Canvas camera={{ position: [0.2, 0.18, 0.24], fov: 40, near: 0.001, far: 5 }}>
          <color attach="background" args={[colors.viewer]} />
          <ambientLight intensity={0.9} />
          <hemisphereLight args={['#FFFFFF', '#59606E', 0.9]} />
          <directionalLight position={[0.3, 0.5, 0.25]} intensity={2.4} />
          <directionalLight position={[-0.35, 0.2, -0.3]} intensity={1.0} />
          <directionalLight position={[0, -0.5, 0.1]} intensity={0.5} />
          <Suspense fallback={null}>
            <ModelScene playback={playback} onBounds={handleBounds} />
          </Suspense>
          <Guides box={box} grid={guides} rulerGeos={ruler?.geos ?? null} />
          {ruler && <LabelProjector anchors={ruler.anchors} onLabels={setLabels} />}
          <CameraRig goal={goal} />
        </Canvas>
      </View>
      <View style={StyleSheet.absoluteFill} pointerEvents="none">
        {labels.map((l) => (
          <View key={l.key} style={[styles.label, { left: l.x - 40, top: l.y - 9 }]}>
            <Text style={[styles.labelText, l.strong && styles.labelStrong]}>{l.text}</Text>
          </View>
        ))}
      </View>
    </View>
  );
}

const styles = StyleSheet.create({
  fill: { flex: 1, backgroundColor: colors.viewer },
  label: { position: 'absolute', width: 80, alignItems: 'center' },
  labelText: { fontSize: 11, fontWeight: '600', color: '#E6EAF2', textShadowColor: 'rgba(0,0,0,0.6)', textShadowRadius: 3 },
  labelStrong: { fontSize: 12, fontWeight: '800', color: '#FFFFFF' },
});
