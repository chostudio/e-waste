import { Canvas } from '@react-three/fiber';
import { Suspense, useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { PanResponder, Platform, StyleSheet, View } from 'react-native';
import * as THREE from 'three';
import { steps } from '../data/demo';
import { colors } from '../theme';
import { CameraRig } from './CameraRig';
import { Guides } from './Guides';
import { DEFAULT_ORBIT, type Orbit, clampOrbit, orbitFromLookAt } from './math';
import { ModelScene, type Playback } from './ModelScene';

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
  onDimensions?: (d: Dimensions) => void;
}

const touchDistance = (touches: { pageX: number; pageY: number }[]) =>
  Math.hypot(touches[0].pageX - touches[1].pageX, touches[0].pageY - touches[1].pageY);

export function ViewerCanvas({ stepIndex, replayKey, resetKey, explode, guides, rulers, onDimensions }: Props) {
  const goal = useRef<Orbit>({ ...DEFAULT_ORBIT, target: DEFAULT_ORBIT.target.clone() });
  const playback = useRef<Playback>({ step: stepIndex, startedAt: Number.NaN, explode });
  const [box, setBox] = useState<THREE.Box3 | null>(null);
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  const host = useRef<any>(null);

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
  }, []);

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
          <Guides box={box} grid={guides} rulers={rulers} />
          <CameraRig goal={goal} />
        </Canvas>
      </View>
    </View>
  );
}

const styles = StyleSheet.create({ fill: { flex: 1, backgroundColor: colors.viewer } });
