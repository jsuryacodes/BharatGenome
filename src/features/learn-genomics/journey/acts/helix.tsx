"use client";

import { useMemo, useRef } from "react";
import { useFrame, useThree } from "@react-three/fiber";
import * as THREE from "three";
import { Anchor, LetterPlate, WorldNote } from "../label";
import {
  COMPLEMENT,
  HELIX,
  fitScale,
  orientStick,
  rand,
  smoothstep,
  type ActProps,
  type BaseLetter,
  type Palette,
} from "../scene-kit";
import { span, timeline, within } from "../timeline";

/**
 * Act II — the double helix, its sequence, and a gene inside it.
 *
 * Chapter 2 (`dna`) builds the molecule in front of the student: base pairs
 * appear outward from the centre as a flat ladder, the ladder extends, and then
 * it winds up into the helix. The winding is a real animation rather than a
 * cut, which is the whole point of the chapter.
 *
 * Chapter 3 (`sequence`) stops the rotation so the strand can be read, and
 * pulls eight consecutive bases out into a readout beside the molecule.
 *
 * Chapter 4 (`gene`) highlights a contiguous stretch. The rest of the helix
 * stays on screen and only desaturates, because a gene is a region *of* this
 * molecule — never a separate object beside it.
 *
 * Geometry note: B-form DNA, right-handed, ten base pairs per turn, with the
 * two backbones 150° apart rather than 180°. That offset is what produces the
 * wide major groove and the narrow minor groove, so it is worth being exact
 * about; everything else here is regularised for legibility.
 */

const CH = { dna: 2, sequence: 3, gene: 4 };
const FROM = 1.72;
const TO = CH.gene + 1.3;

/** Base pairs rendered. Fixed across devices so the composition never changes. */
const PAIRS = 48;
const MID = PAIRS / 2;
const HEIGHT = PAIRS * HELIX.rise;

/** The stretch of the molecule that is the gene, as base-pair indices. */
const GENE_FROM = Math.round(PAIRS * 0.42);
const GENE_TO = Math.round(PAIRS * 0.64);

/** Eight consecutive bases lifted into the readout, matching the panel's aside. */
const READOUT: BaseLetter[] = ["A", "T", "G", "C", "A", "A", "T", "G"];
const READOUT_FROM = Math.round(MID) - 4;

const PLATE = new THREE.BoxGeometry(1, 1, 1);
const ROD = new THREE.CylinderGeometry(1, 1, 1, 8, 1, false);

/** Deterministic illustrative sequence, with the readout window pinned. */
function buildSequence(): BaseLetter[] {
  const letters: BaseLetter[] = ["A", "T", "G", "C"];
  const sequence = Array.from({ length: PAIRS }, (_, i) => {
    return letters[Math.floor(rand(i * 3.77 + 1.5) * 4) % 4];
  });
  READOUT.forEach((letter, i) => {
    sequence[READOUT_FROM + i] = letter;
  });
  return sequence;
}

/** Backbone angle with the twist dialled in: 0 is a flat ladder, 1 is the helix. */
function angleAt(i: number, strand: 0 | 1, twist: number): number {
  return (
    twist * ((i - MID) * Math.PI * 2) / HELIX.bpPerTurn +
    (strand === 1 ? HELIX.strandOffset : 0)
  );
}

function backbone(
  i: number,
  strand: 0 | 1,
  twist: number,
  out: THREE.Vector3,
): THREE.Vector3 {
  const a = angleAt(i, strand, twist);
  return out.set(
    Math.sin(a) * HELIX.radius,
    (i - MID) * HELIX.rise,
    Math.cos(a) * HELIX.radius,
  );
}

export function HelixAct({ palette, detail, letters }: ActProps) {
  const root = useRef<THREE.Group>(null);
  const spinner = useRef<THREE.Group>(null);
  const aspect = useThree((s) => s.viewport.aspect);
  const fit = fitScale(aspect, 1.5, 0.58);

  const sequence = useMemo(() => buildSequence(), []);
  const spinRef = useRef(0);

  const stateRef = useRef({ shown: 0, twist: 0, focus: -1 });

  return (
    <group ref={root} scale={fit}>
      <group ref={spinner}>
        <Strands
          palette={palette}
          detail={detail}
          sequence={sequence}
          rootRef={root}
          spinnerRef={spinner}
          spinRef={spinRef}
          stateRef={stateRef}
        />
        <RungLetters
          letters={letters}
          sequence={sequence}
          stateRef={stateRef}
        />
        <GeneMarkers palette={palette} stateRef={stateRef} />
      </group>

      <Readout palette={palette} letters={letters} />

      <Anchor
        position={[HELIX.radius + 0.35, 1.7, 0]}
        title="Double helix"
        body="Two strands, wound around each other."
        opacity={() => span(2.62, 2.78) * (1 - span(2.94, 3.04))}
      />
      <Anchor
        position={[-HELIX.radius - 0.3, 0.55, 0.4]}
        title="Base pair"
        side="left"
        opacity={() => span(2.7, 2.86) * (1 - span(2.94, 3.04))}
      />
      <Anchor
        position={[HELIX.radius + 0.3, -1.25, 0]}
        title="Backbone"
        body="Sugar and phosphate, repeating."
        opacity={() => span(2.76, 2.92) * (1 - span(2.94, 3.04))}
      />
      <WorldNote
        position={[0, -HEIGHT * 0.28, 0]}
        opacity={() => span(2.8, 2.95) * (1 - span(2.96, 3.06))}
      >
        ten base pairs per turn
      </WorldNote>

      <WorldNote
        position={[0, -2.5, 0]}
        opacity={() => span(3.3, 3.45) * (1 - span(3.88, 3.98))}
      >
        illustrative sequence
      </WorldNote>

      <Anchor
        position={[HELIX.radius + 0.5, ((GENE_FROM + GENE_TO) / 2 - MID) * HELIX.rise, 0]}
        title="Gene"
        body="A region of this DNA — not a separate object."
        tone="accent"
        opacity={() => span(4.2, 4.38) * (1 - span(4.82, 4.95))}
      />
    </group>
  );
}

/* --------------------------------------------------------- backbone and rungs */

interface HelixState {
  shown: number;
  twist: number;
  focus: number;
}

function Strands({
  palette,
  detail,
  sequence,
  rootRef,
  spinnerRef,
  spinRef,
  stateRef,
}: {
  palette: Palette;
  detail: ActProps["detail"];
  sequence: BaseLetter[];
  rootRef: React.RefObject<THREE.Group | null>;
  spinnerRef: React.RefObject<THREE.Group | null>;
  spinRef: React.RefObject<number>;
  stateRef: React.RefObject<HelixState>;
}) {
  const rods = useRef<THREE.InstancedMesh>(null);
  const plates = useRef<THREE.InstancedMesh>(null);

  const sub = detail.helixSegments;
  const rodCapacity = PAIRS * sub * 2;
  const plateCapacity = PAIRS * 2;

  const scratch = useMemo(
    () => ({
      a: new THREE.Vector3(),
      b: new THREE.Vector3(),
      mid: new THREE.Vector3(),
      dir: new THREE.Vector3(),
      matrix: new THREE.Matrix4(),
      quaternion: new THREE.Quaternion(),
      scale: new THREE.Vector3(),
      up: new THREE.Vector3(0, 1, 0),
      holder: new THREE.Object3D(),
      right: new THREE.Vector3(1, 0, 0),
      color: new THREE.Color(),
    }),
    [],
  );

  const colors = useMemo(
    () => ({
      strand: palette.muted.clone().lerp(palette.fg, 0.4),
      dim: palette.muted.clone(),
      accent: palette.accent.clone(),
    }),
    [palette],
  );

  useFrame((_, delta) => {
    const group = rootRef.current;
    if (group) {
      const on = within(FROM, TO);
      if (group.visible !== on) group.visible = on;
      if (!on) return;
    }

    // Presence: arrives out of the stacked pairs of act I, leaves into the
    // packaging act, which catches the molecule and wraps it.
    const appear = span(FROM + 0.06, 1.98);
    const depart = span(CH.gene + 0.7, CH.gene + 1.12);
    const presence = appear * (1 - depart);

    // Build: a short ladder first, then the full length, then the twist.
    const extend = THREE.MathUtils.lerp(0.14, 1, span(1.88, 2.46));
    const twist = span(2.3, 2.66);
    const focus = span(CH.gene + 0.08, CH.gene + 0.32) * (1 - depart);

    const shown = Math.max(2, Math.round(PAIRS * extend));
    const first = Math.max(0, Math.floor(MID - shown / 2));
    const last = Math.min(PAIRS - 1, first + shown - 1);

    // The molecule turns slowly while it is being looked at, and unwinds back
    // to its canonical angle for the sequence chapter so the readout lines up.
    if (!timeline.reduced) spinRef.current += delta * 0.16;
    const hold = 1 - span(2.76, 3.02);
    if (spinnerRef.current) spinnerRef.current.rotation.y = spinRef.current * hold;

    const rodMesh = rods.current;
    const plateMesh = plates.current;
    if (!rodMesh || !plateMesh) return;

    // Instance colours must be rewritten whenever the revealed range grows, not
    // only when the gene highlight changes: a freshly revealed instance still
    // carries the default white that instanceColor is allocated with.
    const recolour =
      Math.abs(focus - stateRef.current.focus) > 0.008 ||
      shown !== stateRef.current.shown;

    let r = 0;
    for (const strand of [0, 1] as const) {
      for (let i = first; i <= last; i++) {
        for (let s = 0; s < sub; s++) {
          const t0 = i + s / sub;
          const t1 = i + (s + 1) / sub;
          if (t1 > last + 1) break;
          backbone(t0, strand, twist, scratch.a);
          backbone(t1, strand, twist, scratch.b);
          rodMesh.setMatrixAt(
            r,
            orientStick(scratch.holder, scratch.a, scratch.b, 0.082, scratch.dir),
          );
          if (recolour) {
            const inGene = i >= GENE_FROM && i <= GENE_TO;
            scratch.color
              .copy(colors.strand)
              .lerp(inGene ? colors.accent : colors.dim, focus * (inGene ? 0.9 : 0.55));
            rodMesh.setColorAt(r, scratch.color);
          }
          r++;
        }
      }
    }
    rodMesh.count = r;
    rodMesh.instanceMatrix.needsUpdate = true;
    if (recolour && rodMesh.instanceColor) rodMesh.instanceColor.needsUpdate = true;

    let p = 0;
    for (let i = first; i <= last; i++) {
      backbone(i, 0, twist, scratch.a);
      backbone(i, 1, twist, scratch.b);
      scratch.mid.addVectors(scratch.a, scratch.b).multiplyScalar(0.5);
      const inGene = i >= GENE_FROM && i <= GENE_TO;
      for (const strand of [0, 1] as const) {
        const end = strand === 0 ? scratch.a : scratch.b;
        scratch.dir.subVectors(scratch.mid, end);
        const length = scratch.dir.length();
        scratch.quaternion.setFromUnitVectors(
          scratch.right,
          scratch.dir.divideScalar(length),
        );
        // A base pair is two flat plates meeting near the axis. They are drawn
        // slightly short of the midpoint so the join stays visible.
        scratch.scale.set(length * 0.92, 0.17, 0.075);
        scratch.a.lerpVectors(end, scratch.mid, 0.46);
        scratch.matrix.compose(
          strand === 0
            ? scratch.a
            : scratch.a.copy(end).lerp(scratch.mid, 0.46),
          scratch.quaternion,
          scratch.scale,
        );
        plateMesh.setMatrixAt(p, scratch.matrix);
        if (recolour) {
          const letter = strand === 0 ? sequence[i] : COMPLEMENT[sequence[i]];
          scratch.color
            .copy(palette.base[letter])
            .lerp(colors.dim, focus * (inGene ? 0 : 0.8));
          plateMesh.setColorAt(p, scratch.color);
        }
        p++;
      }
    }
    plateMesh.count = p;
    plateMesh.instanceMatrix.needsUpdate = true;
    if (recolour && plateMesh.instanceColor) plateMesh.instanceColor.needsUpdate = true;

    (rodMesh.material as THREE.Material).opacity = presence;
    (plateMesh.material as THREE.Material).opacity = presence;
    rodMesh.visible = presence > 0.02;
    plateMesh.visible = presence > 0.02;

    stateRef.current.shown = shown;
    stateRef.current.twist = twist;
    stateRef.current.focus = focus;
  });

  return (
    <group>
      <instancedMesh
        ref={rods}
        args={[ROD, undefined, rodCapacity]}
        frustumCulled={false}
      >
        <meshStandardMaterial
          roughness={0.4}
          metalness={0.1}
          transparent
          opacity={0}
          envMapIntensity={0.6}
        />
      </instancedMesh>
      <instancedMesh
        ref={plates}
        args={[PLATE, undefined, plateCapacity]}
        frustumCulled={false}
      >
        <meshStandardMaterial
          roughness={0.32}
          metalness={0.05}
          transparent
          opacity={0}
          envMapIntensity={0.7}
        />
      </instancedMesh>
    </group>
  );
}

/* ------------------------------------------------------------------- sequence
   Eight bases are lifted off the strand into a vertical readout. The glyph on
   the molecule fades as its rung turns away from the camera, which is both
   honest about the geometry and stops letters from showing through the helix. */

function RungLetters({
  letters,
  sequence,
  stateRef,
}: {
  letters: ActProps["letters"];
  sequence: BaseLetter[];
  stateRef: React.RefObject<HelixState>;
}) {
  const nodes = useRef<(THREE.Group | null)[]>([]);
  const facing = useRef<number[]>(READOUT.map(() => 0));

  const scratch = useMemo(
    () => ({
      point: new THREE.Vector3(),
      outward: new THREE.Vector3(),
      toCamera: new THREE.Vector3(),
      world: new THREE.Vector3(),
    }),
    [],
  );

  useFrame(({ camera }) => {
    const twist = stateRef.current.twist;
    READOUT.forEach((_, k) => {
      const node = nodes.current[k];
      if (!node) return;
      const i = READOUT_FROM + k;
      backbone(i, 0, twist, scratch.point);
      scratch.outward.set(scratch.point.x, 0, scratch.point.z).normalize();
      node.position
        .copy(scratch.point)
        .addScaledVector(scratch.outward, 0.34);
      node.getWorldPosition(scratch.world);
      scratch.toCamera.subVectors(camera.position, scratch.world).normalize();
      node.getWorldDirection(scratch.point);
      // Outward direction in world space, via the node's own transform.
      scratch.point
        .copy(scratch.outward)
        .applyQuaternion(node.parent?.getWorldQuaternion(new THREE.Quaternion()) ?? node.quaternion);
      facing.current[k] = smoothstep(-0.1, 0.5, scratch.point.dot(scratch.toCamera));
    });
  });

  if (!letters) return null;

  return (
    <group>
      {READOUT.map((_, k) => (
        <group
          key={k}
          ref={(node) => {
            nodes.current[k] = node;
          }}
        >
          <LetterPlate
            letter={sequence[READOUT_FROM + k]}
            textures={letters}
            size={0.26}
            billboard
            fade={() =>
              facing.current[k] * span(3.08, 3.28) * (1 - span(3.9, 4.06))
            }
          />
        </group>
      ))}
    </group>
  );
}

/** The readout column beside the molecule, with leader lines to each rung. */
function Readout({
  palette,
  letters,
}: {
  palette: Palette;
  letters: ActProps["letters"];
}) {
  const lines = useRef<THREE.LineSegments>(null);
  const column = useRef<THREE.Group>(null);

  const geometry = useMemo(() => {
    const positions = new Float32Array(READOUT.length * 6);
    const g = new THREE.BufferGeometry();
    g.setAttribute("position", new THREE.BufferAttribute(positions, 3));
    return g;
  }, []);

  const step = 0.42;
  const columnX = 1.7;
  const columnZ = 1.1;

  const scratch = useMemo(() => new THREE.Vector3(), []);

  useFrame(() => {
    const shown = span(3.16, 3.4) * (1 - span(3.9, 4.06));
    if (column.current) {
      column.current.visible = shown > 0.02;
      column.current.scale.setScalar(0.9 + shown * 0.1);
    }
    const line = lines.current;
    if (!line) return;
    line.visible = shown > 0.05;
    (line.material as THREE.LineBasicMaterial).opacity = shown * 0.4;
    if (!line.visible) return;
    const attribute = geometry.getAttribute("position") as THREE.BufferAttribute;
    READOUT.forEach((_, k) => {
      const i = READOUT_FROM + k;
      // Start at the molecule's axis at this base pair, end at the readout row.
      scratch.set(0, (i - MID) * HELIX.rise, 0);
      attribute.setXYZ(k * 2, scratch.x, scratch.y, scratch.z);
      attribute.setXYZ(
        k * 2 + 1,
        columnX - 0.2,
        (READOUT.length / 2 - k - 0.5) * step,
        columnZ,
      );
    });
    attribute.needsUpdate = true;
    geometry.computeBoundingSphere();
  });

  return (
    <group>
      <lineSegments ref={lines} geometry={geometry}>
        <lineBasicMaterial color={palette.muted} transparent opacity={0} />
      </lineSegments>
      <group ref={column} position={[columnX, 0, columnZ]}>
        {READOUT.map((letter, k) => (
          <LetterPlate
            key={k}
            letter={letter}
            textures={letters}
            size={0.32}
            billboard
            position={[0, (READOUT.length / 2 - k - 0.5) * step, 0]}
            fade={() => span(3.2 + k * 0.012, 3.42 + k * 0.012) * (1 - span(3.9, 4.06))}
          />
        ))}
      </group>
    </group>
  );
}

/** Two rings marking where the gene starts and ends along the molecule. */
function GeneMarkers({
  palette,
  stateRef,
}: {
  palette: Palette;
  stateRef: React.RefObject<HelixState>;
}) {
  const group = useRef<THREE.Group>(null);
  const geometry = useMemo(
    () => new THREE.TorusGeometry(HELIX.radius + 0.22, 0.016, 6, 40),
    [],
  );

  useFrame(() => {
    const node = group.current;
    if (!node) return;
    const shown = stateRef.current.focus;
    node.visible = shown > 0.03;
    node.children.forEach((child) => {
      const mesh = child as THREE.Mesh;
      (mesh.material as THREE.Material).opacity = shown * 0.9;
      mesh.scale.setScalar(0.8 + shown * 0.2);
    });
  });

  return (
    <group ref={group}>
      {[GENE_FROM - 0.5, GENE_TO + 0.5].map((i) => (
        <mesh
          key={i}
          geometry={geometry}
          position={[0, (i - MID) * HELIX.rise, 0]}
          rotation={[Math.PI / 2, 0, 0]}
        >
          <meshStandardMaterial
            color={palette.accent}
            roughness={0.35}
            transparent
            opacity={0}
            emissive={palette.accent}
            emissiveIntensity={0.18}
          />
        </mesh>
      ))}
    </group>
  );
}
