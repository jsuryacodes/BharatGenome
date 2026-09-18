"use client";

import { useEffect, useMemo, useRef, useState } from "react";
import { Canvas, useFrame, useThree } from "@react-three/fiber";
import { AdaptiveDpr, PerformanceMonitor } from "@react-three/drei";
import * as THREE from "three";
import { RoomEnvironment } from "three/examples/jsm/environments/RoomEnvironment.js";
import { CameraRig } from "./camera-rig";
import { MolecularAct } from "./acts/molecular";
import { HelixAct } from "./acts/helix";
import { PackagingAct } from "./acts/packaging";
import { VariationAct } from "./acts/variation";
import { PopulationAct } from "./acts/population";
import { RepresentationAct } from "./acts/representation";
import {
  detailFor,
  downgrade,
  rand,
  useDetail,
  useLetterTextures,
  usePalette,
  type ActProps,
  type Detail,
  type Palette,
  type Tier,
} from "./scene-kit";
import { timeline } from "./timeline";

/**
 * The persistent 3D world.
 *
 * One scene, one camera, every act mounted for the life of the page. Acts switch
 * their own group off when they are off stage, so nothing is torn down and
 * rebuilt while the user scrolls — which is what lets the camera fly from a
 * nucleotide to a population without a single hitch.
 *
 * The canvas is transparent: the page's own background shows through, so the 3D
 * sits on BharatGenome's paper rather than in a black void, and follows the
 * light/dark theme with it.
 */
export function JourneyScene({ rendering }: { rendering: boolean }) {
  const palette = usePalette();
  const base = useDetail();
  const [tier, setTier] = useState<Tier | null>(null);
  const detail = useMemo<Detail>(
    () => (tier ? detailFor(tier) : base),
    [tier, base],
  );
  const letters = useLetterTextures(palette);

  return (
    <Canvas
      className="!absolute inset-0"
      style={{ touchAction: "pan-y" }}
      // Rendering stops dead once the journey scrolls out of view, so the
      // reference material below it costs nothing.
      frameloop={rendering ? "always" : "never"}
      dpr={detail.dpr}
      gl={{
        antialias: detail.tier !== "low",
        alpha: true,
        powerPreference: "high-performance",
      }}
      camera={{ position: [0, 0.1, 4.6], fov: 34, near: 0.05, far: 200 }}
      onCreated={({ gl }) => {
        gl.toneMapping = THREE.ACESFilmicToneMapping;
        gl.toneMappingExposure = 1.05;
      }}
    >
      <PerformanceMonitor
        onDecline={() => setTier((current) => downgrade(current ?? base.tier))}
      />
      <AdaptiveDpr />
      <Lighting palette={palette} />
      <CameraRig />
      <Acts palette={palette} detail={detail} letters={letters} />
      {detail.motes > 0 && <Motes palette={palette} count={detail.motes} />}
    </Canvas>
  );
}

function Acts(props: ActProps) {
  return (
    <>
      <MolecularAct {...props} />
      <HelixAct {...props} />
      <PackagingAct {...props} />
      <VariationAct {...props} />
      <PopulationAct {...props} />
      <RepresentationAct {...props} />
    </>
  );
}

/* ------------------------------------------------------------------- lighting
   A key light, a cool fill, a warm rim, and a procedurally generated room
   environment for the reflections. The environment is built from three.js's
   bundled RoomEnvironment rather than an HDRI file, so there is no asset to
   download and nothing to fetch at runtime. */

function Lighting({ palette }: { palette: Palette }) {
  const gl = useThree((s) => s.gl);

  // The room is dimmed before the environment map is generated, rather than by
  // turning down scene.environmentIntensity afterwards, so the strength is
  // baked into the texture and every material's own envMapIntensity stays
  // meaningful on its own.
  const dim = palette.dark ? 0.5 : 0.34;

  const environment = useMemo(() => {
    const generator = new THREE.PMREMGenerator(gl);
    const room = new RoomEnvironment();
    room.traverse((node) => {
      const material = (node as THREE.Mesh).material;
      if (!material || Array.isArray(material)) return;
      const standard = material as THREE.MeshStandardMaterial;
      standard.color?.multiplyScalar(dim);
      standard.emissive?.multiplyScalar(dim);
    });
    const target = generator.fromScene(room, 0.04);
    generator.dispose();
    room.traverse((node) => {
      (node as THREE.Mesh).geometry?.dispose();
    });
    return target.texture;
  }, [gl, dim]);

  useEffect(() => () => environment.dispose(), [environment]);

  return (
    <>
      <primitive object={environment} attach="environment" />
      <fog attach="fog" args={[palette.bg.getHex(), 26, 74]} />
      <hemisphereLight
        args={[palette.surface, palette.bg, palette.dark ? 0.75 : 0.55]}
      />
      <directionalLight
        position={[5, 7, 6]}
        intensity={palette.dark ? 1.7 : 2.1}
      />
      <directionalLight
        position={[-6, -1.5, -5]}
        intensity={0.6}
        color={palette.global}
      />
      <pointLight
        position={[0, 3.5, -8]}
        intensity={palette.dark ? 22 : 14}
        distance={40}
        decay={1.6}
        color={palette.accent}
      />
    </>
  );
}

/* ---------------------------------------------------------------------- motes
   A very sparse dust field. It exists to make the camera's movement legible —
   without something at an intermediate depth, a long dolly reads as a zoom. */

function Motes({ palette, count }: { palette: Palette; count: number }) {
  const points = useRef<THREE.Points>(null);

  const geometry = useMemo(() => {
    const positions = new Float32Array(count * 3);
    for (let i = 0; i < count; i++) {
      positions[i * 3] = (rand(i * 1.3) - 0.5) * 60;
      positions[i * 3 + 1] = (rand(i * 2.7 + 5) - 0.5) * 34;
      positions[i * 3 + 2] = (rand(i * 4.1 + 9) - 0.5) * 44;
    }
    const g = new THREE.BufferGeometry();
    g.setAttribute("position", new THREE.BufferAttribute(positions, 3));
    return g;
  }, [count]);

  useEffect(() => () => geometry.dispose(), [geometry]);

  useFrame(({ clock }) => {
    const node = points.current;
    if (!node) return;
    node.rotation.y = timeline.reduced ? 0 : clock.elapsedTime * 0.008;
    // Motes only earn their place once the camera is far enough out to have
    // depth to read; up close they would just be specks on a molecule.
    const shown = THREE.MathUtils.clamp((timeline.t - 5.2) / 1.6, 0, 1);
    (node.material as THREE.PointsMaterial).opacity = shown * 0.3;
    node.visible = shown > 0.02;
  });

  return (
    <points ref={points} geometry={geometry} frustumCulled={false}>
      <pointsMaterial
        color={palette.muted}
        size={0.055}
        sizeAttenuation
        transparent
        opacity={0}
        depthWrite={false}
      />
    </points>
  );
}
