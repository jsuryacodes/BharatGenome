"use client";

import { useMemo, useRef } from "react";
import { useFrame, useThree } from "@react-three/fiber";
import * as THREE from "three";
import { createPersonGeometry } from "../figure";
import { Anchor, WorldNote } from "../label";
import {
  fitScale,
  rand,
  type ActProps,
  type BaseLetter,
  type Palette,
} from "../scene-kit";
import { span, timeline, within } from "../timeline";

/**
 * Act IV — a person carries a genome, two people differ, and one position is
 * the difference.
 *
 * Chapter 7 (`human-genome`) puts the genome the previous act just assembled
 * inside a person, so the abstraction lands somewhere concrete.
 *
 * Chapter 8 (`variation`) brings in a second person. The two figures are
 * identical on purpose: the glyph is featureless and never varies, because
 * nothing about genetic variation is visible from the outside. Everything that
 * differs between them is shown in the sequence, never in the body.
 *
 * Chapters 9 (`variant`) and 10 (`allele`) dive into one position: the camera
 * flies from 18 units out to 6.5, so the sequence strips are built at the size
 * they need to be for the close-up and simply start out small and far away.
 */

const CH = { human: 7, variation: 8, variant: 9, allele: 10 };
const FROM = 6.58;
const TO = CH.allele + 1.35;

/** Four individuals over the same eight positions. Position 4 is the variable
 *  one; everything else is identical, which is the honest proportion for the
 *  point being made. Illustrative, and labelled as such on screen. */
const PEOPLE: BaseLetter[][] = [
  ["A", "T", "G", "C", "A", "A", "T", "G"],
  ["A", "T", "G", "C", "G", "A", "T", "G"],
  ["A", "T", "G", "C", "A", "A", "T", "G"],
  ["A", "T", "G", "C", "G", "A", "T", "G"],
];
const VARIABLE = 4;
const COLS = PEOPLE[0].length;
const ROWS = PEOPLE.length;
const CELL = 0.62;
const CELL_SIZE = 0.56;

/** Row height in the two-person layout, then in the four-person layout. */
const PAIR_Y = [0.62, -0.62, -2, -2];
const QUAD_Y = [1.52, 0.52, -0.48, -1.48];

const CELL_GEOMETRY = new THREE.BoxGeometry(1, 1, 1);
const CHROMATIN = new THREE.CapsuleGeometry(0.4, 1.1, 3, 6);
const PLANE = new THREE.PlaneGeometry(1, 1);

export function VariationAct({ palette, detail, letters }: ActProps) {
  const root = useRef<THREE.Group>(null);
  const aspect = useThree((s) => s.viewport.aspect);
  const fit = fitScale(aspect, 1.5, 0.6);
  const portrait = aspect < 1;

  return (
    <group ref={root}>
      <People
        palette={palette}
        detail={detail}
        rootRef={root}
        portrait={portrait}
        fit={fit}
      />
      <group scale={fit}>
        <Sequences palette={palette} letters={letters} />
      </group>
    </group>
  );
}

/* ------------------------------------------------------------------- figures */

const FIGURE_SCALE = 7;
/** Feet offset that puts the chest on the origin, where the genome arrives. */
const FIGURE_Y = -0.45 * FIGURE_SCALE;

function People({
  palette,
  detail,
  rootRef,
  portrait,
  fit,
}: {
  palette: Palette;
  detail: ActProps["detail"];
  rootRef: React.RefObject<THREE.Group | null>;
  portrait: boolean;
  fit: number;
}) {
  const figures = useRef<(THREE.Group | null)[]>([]);
  const geometry = useMemo(() => createPersonGeometry("high"), []);
  const spread = portrait ? 2.5 : 3.6;

  const colors = useMemo(
    () => ({
      body: palette.muted.clone().lerp(palette.fg, 0.22),
    }),
    [palette],
  );

  useFrame(() => {
    const group = rootRef.current;
    if (group) {
      const on = within(FROM, TO);
      if (group.visible !== on) group.visible = on;
      if (!on) return;
    }

    // The first figure arrives as the karyotype of the previous act contracts
    // into it; the second joins for the variation chapter.
    const arrive = [
      span(CH.human - 0.15, CH.human + 0.3),
      span(CH.variation - 0.42, CH.variation + 0.16),
    ];
    // Both leave before the camera dives into the sequence.
    const leave = span(CH.variation + 0.55, CH.variation + 0.92);

    figures.current.forEach((node, i) => {
      if (!node) return;
      const presence = arrive[i] * (1 - leave);
      // One figure sits centred; two move apart.
      const pairing = arrive[1];
      const x = i === 0 ? -spread * pairing : spread;
      node.position.set(x * fit, FIGURE_Y * fit, 0);
      const scale = FIGURE_SCALE * fit * (0.9 + presence * 0.1);
      node.scale.setScalar(Math.max(0.0001, scale));
      node.visible = presence > 0.02;
      node.traverse((child) => {
        const mesh = child as THREE.Mesh;
        if (mesh.material) (mesh.material as THREE.Material).opacity = presence;
      });
    });
  });

  return (
    <group>
      {[0, 1].map((i) => (
        <group
          key={i}
          ref={(node) => {
            figures.current[i] = node;
          }}
        >
          <mesh geometry={geometry}>
            <meshStandardMaterial
              color={colors.body}
              roughness={0.52}
              metalness={0.02}
              transparent
              opacity={0}
              envMapIntensity={0.5}
            />
          </mesh>
          <GenomeCluster palette={palette} detail={detail} seed={i * 91.3} />
        </group>
      ))}

      <Anchor
        position={[0.32, 0.12, 0.3]}
        title="One genome"
        body="In almost every cell."
        tone="accent"
        opacity={() =>
          span(CH.human + 0.24, CH.human + 0.42) *
          (1 - span(CH.human + 0.75, CH.human + 0.9))
        }
      />
      <WorldNote
        position={[0, -4.4, 0]}
        opacity={() =>
          span(CH.variation + 0.1, CH.variation + 0.26) *
          (1 - span(CH.variation + 0.5, CH.variation + 0.66))
        }
      >
        two people · more than 99% identical in sequence
      </WorldNote>
    </group>
  );
}

/** The genome, held at the chest: forty-six condensed forms in a tight cluster. */
function GenomeCluster({
  palette,
  detail,
  seed,
}: {
  palette: Palette;
  detail: ActProps["detail"];
  seed: number;
}) {
  const mesh = useRef<THREE.InstancedMesh>(null);
  const count = 46;

  const layout = useMemo(() => {
    // A deterministic cluster inside a small sphere, so it reads as "all of it,
    // packed" rather than as any particular arrangement.
    return Array.from({ length: count }, (_, i) => {
      const u = rand(seed + i * 1.7);
      const v = rand(seed + i * 3.1 + 11);
      const w = rand(seed + i * 5.9 + 23);
      const theta = u * Math.PI * 2;
      const phi = Math.acos(2 * v - 1);
      const r = 0.045 + 0.03 * Math.cbrt(w);
      return {
        position: new THREE.Vector3(
          Math.sin(phi) * Math.cos(theta) * r,
          Math.cos(phi) * r * 0.85,
          Math.sin(phi) * Math.sin(theta) * r,
        ),
        rotation: new THREE.Euler(u * 3, v * 3, w * 3),
        scale: 0.012 + rand(seed + i * 7.3) * 0.006,
      };
    });
  }, [seed]);

  const scratch = useMemo(
    () => ({ matrix: new THREE.Matrix4(), quaternion: new THREE.Quaternion(), scale: new THREE.Vector3() }),
    [],
  );
  const ready = useRef(false);

  useFrame(({ clock }) => {
    const node = mesh.current;
    if (!node) return;
    // Static layout: written once, then only the whole cluster turns.
    if (!ready.current) {
      layout.forEach((item, i) => {
        scratch.quaternion.setFromEuler(item.rotation);
        scratch.scale.setScalar(item.scale);
        scratch.matrix.compose(item.position, scratch.quaternion, scratch.scale);
        node.setMatrixAt(i, scratch.matrix);
      });
      node.instanceMatrix.needsUpdate = true;
      ready.current = true;
    }
    node.rotation.y = timeline.reduced ? 0 : clock.elapsedTime * 0.22;
    const presence =
      span(CH.human + 0.05, CH.human + 0.3) *
      (1 - span(CH.variation + 0.5, CH.variation + 0.9));
    (node.material as THREE.Material).opacity = presence;
    node.visible = presence > 0.02;
  });

  return (
    <instancedMesh
      ref={mesh}
      args={[CHROMATIN, undefined, count]}
      position={[0, 0.45, 0.085]}
      frustumCulled={false}
    >
      <meshStandardMaterial
        color={palette.accent}
        roughness={0.4}
        metalness={0.05}
        transparent
        opacity={0}
        emissive={palette.accent}
        emissiveIntensity={detail.tier === "low" ? 0.1 : 0.16}
      />
    </instancedMesh>
  );
}

/* ----------------------------------------------------------------- sequences */

function Sequences({
  palette,
  letters,
}: {
  palette: Palette;
  letters: ActProps["letters"];
}) {
  const cells = useRef<THREE.InstancedMesh>(null);
  const marker = useRef<THREE.Group>(null);
  const glyphs = useRef<(THREE.Mesh | null)[]>([]);

  const scratch = useMemo(
    () => ({
      matrix: new THREE.Matrix4(),
      position: new THREE.Vector3(),
      quaternion: new THREE.Quaternion(),
      scale: new THREE.Vector3(),
      color: new THREE.Color(),
    }),
    [],
  );

  const colors = useMemo(
    () => ({ dim: palette.border.clone().lerp(palette.muted, 0.5) }),
    [palette],
  );

  /** Row y, and how present the row is, at the current scroll position. */
  const rowStateRef = useRef(
    Array.from({ length: ROWS }, () => ({ y: 0, presence: 0 })),
  );

  useFrame(() => {
    const appear = span(CH.variation + 0.34, CH.variation + 0.86);
    const quad = span(CH.allele - 0.15, CH.allele + 0.35);
    const focus = span(CH.variant + 0.02, CH.variant + 0.3);
    const leave = span(CH.allele + 0.72, CH.allele + 1.2);
    const presence = appear * (1 - leave);

    for (let row = 0; row < ROWS; row++) {
      rowStateRef.current[row].y = THREE.MathUtils.lerp(PAIR_Y[row], QUAD_Y[row], quad);
      rowStateRef.current[row].presence = (row < 2 ? 1 : quad) * presence;
    }

    const node = cells.current;
    if (!node) return;
    node.visible = presence > 0.02;
    (node.material as THREE.Material).opacity = presence;
    if (!node.visible) return;

    let i = 0;
    for (let row = 0; row < ROWS; row++) {
      const state = rowStateRef.current[row];
      for (let col = 0; col < COLS; col++) {
        const variable = col === VARIABLE;
        scratch.position.set((col - (COLS - 1) / 2) * CELL, state.y, 0);
        const lift = variable ? focus * 0.16 : 0;
        scratch.scale.set(
          CELL_SIZE,
          CELL_SIZE * (0.42 + state.presence * 0.58) + lift,
          0.2 + lift,
        );
        scratch.matrix.compose(scratch.position, scratch.quaternion, scratch.scale);
        node.setMatrixAt(i, scratch.matrix);
        scratch.color
          .copy(palette.base[PEOPLE[row][col]])
          .lerp(colors.dim, variable ? 0 : focus * 0.82)
          .multiplyScalar(0.35 + state.presence * 0.65);
        node.setColorAt(i, scratch.color);
        i++;
      }
    }
    node.count = i;
    node.instanceMatrix.needsUpdate = true;
    if (node.instanceColor) node.instanceColor.needsUpdate = true;

    // Glyphs ride their cells.
    glyphs.current.forEach((glyph, index) => {
      if (!glyph) return;
      const row = Math.floor(index / COLS);
      const col = index - row * COLS;
      const state = rowStateRef.current[row];
      glyph.position.set((col - (COLS - 1) / 2) * CELL, state.y, 0.2);
      const shown =
        state.presence *
        (col === VARIABLE ? 1 : 1 - focus * 0.72) *
        span(CH.variation + 0.5, CH.variation + 0.9);
      (glyph.material as THREE.Material).opacity = shown;
      glyph.visible = shown > 0.02;
    });

    const flag = marker.current;
    if (flag) {
      flag.visible = focus > 0.03;
      flag.position.set((VARIABLE - (COLS - 1) / 2) * CELL, 0, 0);
      flag.children.forEach((child) => {
        const mesh = child as THREE.Mesh;
        (mesh.material as THREE.Material).opacity = focus * 0.85;
      });
      flag.scale.setScalar(0.9 + focus * 0.1);
    }
  });

  const cellCount = ROWS * COLS;

  return (
    <group>
      <instancedMesh
        ref={cells}
        args={[CELL_GEOMETRY, undefined, cellCount]}
        frustumCulled={false}
      >
        <meshStandardMaterial
          roughness={0.35}
          metalness={0.04}
          transparent
          opacity={0}
          envMapIntensity={0.6}
        />
      </instancedMesh>

      {letters &&
        Array.from({ length: cellCount }, (_, index) => {
          const row = Math.floor(index / COLS);
          const col = index - row * COLS;
          return (
            <mesh
              key={index}
              geometry={PLANE}
              scale={0.3}
              ref={(mesh) => {
                glyphs.current[index] = mesh;
              }}
            >
              <meshBasicMaterial
                map={letters[PEOPLE[row][col]]}
                transparent
                opacity={0}
                depthWrite={false}
                toneMapped={false}
              />
            </mesh>
          );
        })}

      {/* Two brackets around the variable column: the variant is a position,
          not a thing, so it is marked rather than drawn. */}
      <group ref={marker}>
        {[1, -1].map((side) => (
          <mesh key={side} position={[0, side * 1.15, 0]}>
            <boxGeometry args={[CELL * 1.08, 0.035, 0.035]} />
            <meshStandardMaterial
              color={palette.accent}
              roughness={0.4}
              transparent
              opacity={0}
              emissive={palette.accent}
              emissiveIntensity={0.2}
            />
          </mesh>
        ))}
      </group>

      <WorldNote
        position={[-COLS * CELL * 0.5 - 0.7, PAIR_Y[0], 0]}
        align="left"
        opacity={() =>
          span(CH.variation + 0.5, CH.variation + 0.72) *
          (1 - span(CH.allele - 0.1, CH.allele + 0.1))
        }
      >
        person 1
      </WorldNote>
      <WorldNote
        position={[-COLS * CELL * 0.5 - 0.7, PAIR_Y[1], 0]}
        align="left"
        opacity={() =>
          span(CH.variation + 0.54, CH.variation + 0.76) *
          (1 - span(CH.allele - 0.1, CH.allele + 0.1))
        }
      >
        person 2
      </WorldNote>

      <Anchor
        position={[(VARIABLE - (COLS - 1) / 2) * CELL + 0.2, 1.35, 0.3]}
        title="Variant"
        body="One position where the sequences differ."
        tone="accent"
        opacity={() =>
          span(CH.variant + 0.18, CH.variant + 0.36) *
          (1 - span(CH.variant + 0.78, CH.variant + 0.92))
        }
      />
      <WorldNote
        position={[0, -1.55, 0]}
        opacity={() =>
          span(CH.variant + 0.42, CH.variant + 0.58) *
          (1 - span(CH.variant + 0.85, CH.variant + 0.97))
        }
      >
        not automatically harmful, protective, or meaningful
      </WorldNote>

      <Anchor
        position={[(VARIABLE - (COLS - 1) / 2) * CELL + 0.25, -1.9, 0.3]}
        title="Allele"
        body="One of the versions found at this position."
        tone="accent"
        opacity={() =>
          span(CH.allele + 0.3, CH.allele + 0.46) *
          (1 - span(CH.allele + 0.82, CH.allele + 0.96))
        }
      />
      <WorldNote
        position={[0, 2.25, 0]}
        opacity={() =>
          span(CH.allele + 0.16, CH.allele + 0.34) *
          (1 - span(CH.allele + 0.85, CH.allele + 1.0))
        }
      >
        four individuals · one position · illustrative
      </WorldNote>
    </group>
  );
}
