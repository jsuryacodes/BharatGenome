"use client";

import { useLayoutEffect, useMemo, useRef } from "react";
import { useFrame } from "@react-three/fiber";
import * as THREE from "three";
import { BASES, type BaseLetter, type Palette } from "./scene-kit";

/* ------------------------------------------------------------------- model
   Ball-and-stick, built from explicit atom positions and a bond list. The ring
   topologies below are the real ones: a pyrimidine is a single six-membered
   ring, a purine is a six-membered ring fused to a five-membered ring, and the
   sugar is a five-membered furanose. Bond lengths and angles are regularised
   for legibility, so this is a faithful educational model rather than a
   molecularly exact one. */

export interface Atom {
  p: readonly [number, number, number];
  /** Radius multiplier. 1 = ring atom. */
  r?: number;
  /** 0 ring atom, 1 heteroatom highlight, 2 attached group. */
  kind?: 0 | 1 | 2;
  /** Which sub-part of a composed molecule this atom belongs to. */
  part?: number;
}

export type Bond = readonly [number, number, (1 | 2)?];

export interface MoleculeModel {
  atoms: Atom[];
  bonds: Bond[];
  /** Index of the atom that bonds to the sugar (bases) or the sugar (groups). */
  anchor: number;
  /** Index of the atom that carries the hydrogen bonds, on the pairing edge. */
  pairEdge: number;
}

const TAU = Math.PI * 2;

function ringVertices(
  count: number,
  radius: number,
  cx: number,
  cy: number,
  phase = 0,
): [number, number][] {
  return Array.from({ length: count }, (_, i) => {
    const a = phase + (i * TAU) / count;
    return [cx + Math.cos(a) * radius, cy + Math.sin(a) * radius] as [number, number];
  });
}

const RING = 0.4;
/** Distance from a ring atom out to an attached group (=O, –NH₂, –CH₃). */
const GROUP = 0.33;

/** Group hanging off ring vertex `v`, pointing away from ring centre `c`. */
function group(
  v: [number, number],
  c: [number, number],
): readonly [number, number, number] {
  const dx = v[0] - c[0];
  const dy = v[1] - c[1];
  const len = Math.hypot(dx, dy) || 1;
  return [v[0] + (dx / len) * GROUP, v[1] + (dy / len) * GROUP, 0] as const;
}

/** Pyrimidine: one six-membered ring. Thymine and cytosine. */
function pyrimidine(letter: "T" | "C"): MoleculeModel {
  // Ring order from the attachment atom: N1, C2, N3, C4, C5, C6.
  const v = ringVertices(6, RING, 0, 0, Math.PI);
  const centre: [number, number] = [0, 0];
  const atoms: Atom[] = v.map(([x, y], i) => ({
    p: [x, y, 0] as const,
    kind: i === 0 || i === 2 ? 1 : 0,
  }));
  const bonds: Bond[] = [
    [0, 1],
    [1, 2],
    [2, 3, 2],
    [3, 4],
    [4, 5, 2],
    [5, 0],
  ];
  // C2 carries =O in both; C4 carries =O on thymine and –NH₂ on cytosine;
  // thymine additionally carries the –CH₃ that distinguishes it from uracil.
  atoms.push({ p: group(v[1], centre), r: 0.82, kind: 2 });
  bonds.push([1, atoms.length - 1, 2]);
  atoms.push({ p: group(v[3], centre), r: 0.82, kind: 2 });
  bonds.push([3, atoms.length - 1, letter === "T" ? 2 : 1]);
  if (letter === "T") {
    atoms.push({ p: group(v[4], centre), r: 0.78, kind: 2 });
    bonds.push([4, atoms.length - 1]);
  }
  return { atoms, bonds, anchor: 0, pairEdge: 3 };
}

/** Purine: a six-membered ring fused to a five-membered ring. Adenine, guanine. */
function purine(letter: "A" | "G"): MoleculeModel {
  const cx = 0.3;
  const six = ringVertices(6, RING, cx, 0);
  // Vertices at 120° and 180° are the fused pair (C5 and C4).
  const c5 = six[2];
  const c4 = six[3];
  const mid: [number, number] = [(c5[0] + c4[0]) / 2, (c5[1] + c4[1]) / 2];
  const dir: [number, number] = [c4[0] - c5[0], c4[1] - c5[1]];
  const len = Math.hypot(dir[0], dir[1]);
  // Outward normal of the fused edge, away from the six-ring centre.
  let nx = -dir[1] / len;
  let ny = dir[0] / len;
  if (nx * (mid[0] - cx) + ny * mid[1] < 0) {
    nx = -nx;
    ny = -ny;
  }
  const side = RING;
  const r5 = side / (2 * Math.sin(Math.PI / 5));
  const a5 = side / (2 * Math.tan(Math.PI / 5));
  const pc: [number, number] = [mid[0] + nx * a5, mid[1] + ny * a5];
  const start = Math.atan2(c5[1] - pc[1], c5[0] - pc[0]);
  // N7, C8, N9 continue around the five-ring from C5.
  const five = [1, 2, 3].map((k) => {
    const a = start + (k * TAU) / 5;
    return [pc[0] + Math.cos(a) * r5, pc[1] + Math.sin(a) * r5] as [number, number];
  });

  const centre: [number, number] = [cx, 0];
  // 0 C4, 1 N3, 2 C2, 3 N1, 4 C6, 5 C5, 6 N7, 7 C8, 8 N9
  const order: [number, number][] = [
    c4,
    six[4],
    six[5],
    six[0],
    six[1],
    c5,
    five[0],
    five[1],
    five[2],
  ];
  const atoms: Atom[] = order.map(([x, y], i) => ({
    p: [x, y, 0] as const,
    kind: i === 1 || i === 3 || i === 6 || i === 8 ? 1 : 0,
  }));
  const bonds: Bond[] = [
    [0, 1],
    [1, 2, 2],
    [2, 3],
    [3, 4, 2],
    [4, 5],
    [5, 0, 2],
    [5, 6],
    [6, 7, 2],
    [7, 8],
    [8, 0],
  ];
  // C6 carries –NH₂ on adenine, =O on guanine; guanine also carries –NH₂ on C2.
  atoms.push({ p: group(six[1], centre), r: 0.82, kind: 2 });
  bonds.push([4, atoms.length - 1, letter === "G" ? 2 : 1]);
  if (letter === "G") {
    atoms.push({ p: group(six[5], centre), r: 0.82, kind: 2 });
    bonds.push([2, atoms.length - 1]);
  }
  return { atoms, bonds, anchor: 8, pairEdge: 3 };
}

/** Shift a model so its anchor atom sits at the origin. */
function anchored(model: MoleculeModel): MoleculeModel {
  const [ax, ay, az] = model.atoms[model.anchor].p;
  return {
    ...model,
    atoms: model.atoms.map((a) => ({
      ...a,
      p: [a.p[0] - ax, a.p[1] - ay, a.p[2] - az] as const,
    })),
  };
}

export const BASE_MODELS: Record<BaseLetter, MoleculeModel> = {
  A: anchored(purine("A")),
  G: anchored(purine("G")),
  T: anchored(pyrimidine("T")),
  C: anchored(pyrimidine("C")),
};

/** Longest reach of each base from its anchor — used to space the helix rungs. */
export const BASE_REACH: Record<BaseLetter, number> = Object.fromEntries(
  BASES.map((b) => [
    b,
    Math.max(...BASE_MODELS[b].atoms.map((a) => a.p[0])),
  ]),
) as Record<BaseLetter, number>;

/** Deoxyribose: a five-membered furanose ring, slightly puckered. */
export const SUGAR: MoleculeModel = (() => {
  const v = ringVertices(5, 0.36, 0, 0, Math.PI * 0.1);
  const atoms: Atom[] = v.map(([x, y], i) => ({
    p: [x, y, i === 0 ? 0.07 : i === 2 ? -0.05 : 0] as const,
    // The ring oxygen is the heteroatom.
    kind: i === 0 ? 1 : 0,
  }));
  const bonds: Bond[] = [
    [0, 1],
    [1, 2],
    [2, 3],
    [3, 4],
    [4, 0],
  ];
  // C5′, the carbon that carries the phosphate.
  atoms.push({ p: [-0.28, 0.5, 0.02] as const, r: 0.9 });
  bonds.push([1, atoms.length - 1]);
  // 3′ hydroxyl, where the next nucleotide attaches.
  atoms.push({ p: [0.24, -0.62, -0.04] as const, r: 0.82, kind: 2 });
  bonds.push([3, atoms.length - 1]);
  return { atoms, bonds, anchor: 4, pairEdge: 5 };
})();

/** Phosphate: a central phosphorus with four tetrahedral oxygens. */
export const PHOSPHATE: MoleculeModel = (() => {
  const d = 0.36;
  const t: readonly [number, number, number][] = [
    [d, d, d],
    [-d, -d, d],
    [-d, d, -d],
    [d, -d, -d],
  ];
  const atoms: Atom[] = [{ p: [0, 0, 0] as const, r: 1.15 }];
  const bonds: Bond[] = [];
  t.forEach((p, i) => {
    atoms.push({ p, r: 0.92, kind: 2 });
    bonds.push([0, i + 1, i === 0 ? 2 : 1]);
  });
  return { atoms, bonds, anchor: 1, pairEdge: 0 };
})();

/* ------------------------------------------------------------------ compose
   Several models joined into one, so a whole nucleotide is a single pair of
   instanced draw calls and its parts can still be coloured separately. */

export interface Part {
  model: MoleculeModel;
  position?: readonly [number, number, number];
  /** Applied as Y then X then Z, i.e. three.js default Euler order. */
  rotation?: readonly [number, number, number];
  scale?: number;
  /** Index into the `parts` colour array passed to <BallStick />. */
  part: number;
}

/** Bond between two atoms of two different parts: [partIndex, atomIndex]. */
export type Link = readonly [readonly [number, number], readonly [number, number], (1 | 2)?];

export interface ComposedMolecule extends MoleculeModel {
  /** Atom index of `parts[i].model` atom `j`, as `offsets[i] + j`. */
  offsets: number[];
}

export function compose(parts: Part[], links: Link[] = []): ComposedMolecule {
  const atoms: Atom[] = [];
  const bonds: Bond[] = [];
  const offsets: number[] = [];
  const holder = new THREE.Object3D();
  const v = new THREE.Vector3();

  parts.forEach((part) => {
    offsets.push(atoms.length);
    holder.position.set(...(part.position ?? [0, 0, 0]));
    holder.rotation.set(...(part.rotation ?? [0, 0, 0]));
    const scale = part.scale ?? 1;
    holder.scale.setScalar(scale);
    holder.updateMatrix();
    const base = atoms.length;
    part.model.atoms.forEach((atom) => {
      v.set(...atom.p).applyMatrix4(holder.matrix);
      atoms.push({
        p: [v.x, v.y, v.z] as const,
        r: (atom.r ?? 1) * scale,
        kind: atom.kind,
        part: part.part,
      });
    });
    part.model.bonds.forEach(([a, b, order]) => {
      bonds.push([base + a, base + b, order]);
    });
  });

  links.forEach(([from, to, order]) => {
    bonds.push([
      offsets[from[0]] + from[1],
      offsets[to[0]] + to[1],
      order,
    ]);
  });

  return { atoms, bonds, offsets, anchor: 0, pairEdge: 0 };
}

/* ------------------------------------------------------------------ renderer */

const SPHERE = new THREE.SphereGeometry(1, 20, 14);
const CYLINDER = new THREE.CylinderGeometry(1, 1, 1, 10, 1, true);
const UP = new THREE.Vector3(0, 1, 0);

export interface BallStickProps {
  model: MoleculeModel;
  /** Colour for every atom, or one colour per `Atom.part`. */
  color: THREE.Color | THREE.Color[];
  palette: Palette;
  /** Base atom radius. */
  scale?: number;
  bondRadius?: number;
  opacity?: number;
  /** Per-frame opacity, evaluated in useFrame so fading costs no re-render. */
  fade?: () => number;
  /** Renders the model dimmed, for context behind the focused molecule. */
  muted?: boolean;
}

/**
 * Draws one molecule as instanced spheres and cylinders — two draw calls per
 * molecule regardless of how many atoms it has.
 */
export function BallStick({
  model,
  color,
  palette,
  scale = 0.115,
  bondRadius = 0.035,
  opacity = 1,
  fade,
  muted = false,
}: BallStickProps) {
  const atomsRef = useRef<THREE.InstancedMesh>(null);
  const bondsRef = useRef<THREE.InstancedMesh>(null);
  const shown = useRef(-1);

  useFrame(() => {
    if (!fade) return;
    const next = Math.max(0, Math.min(1, fade())) * opacity;
    if (Math.abs(next - shown.current) < 0.004) return;
    shown.current = next;
    for (const mesh of [atomsRef.current, bondsRef.current]) {
      if (!mesh) continue;
      (mesh.material as THREE.Material).opacity = next;
      mesh.visible = next > 0.01;
    }
  });

  const palettes = useMemo(() => {
    const sources = Array.isArray(color) ? color : [color];
    return sources.map((source) => {
      const ring = source.clone();
      const hetero = source.clone().lerp(palette.dark ? palette.bg : palette.fg, 0.3);
      const attached = source
        .clone()
        .lerp(palette.surface, palette.dark ? 0.15 : 0.4);
      const bond = source.clone().lerp(palette.muted, 0.45);
      if (!muted) return { ring, hetero, attached, bond };
      const sink = palette.muted;
      return {
        ring: ring.lerp(sink, 0.72),
        hetero: hetero.lerp(sink, 0.72),
        attached: attached.lerp(sink, 0.72),
        bond: bond.lerp(sink, 0.72),
      };
    });
  }, [color, palette, muted]);

  useLayoutEffect(() => {
    const atomMesh = atomsRef.current;
    const bondMesh = bondsRef.current;
    if (!atomMesh || !bondMesh) return;

    const m = new THREE.Matrix4();
    const a = new THREE.Vector3();
    const b = new THREE.Vector3();
    const dir = new THREE.Vector3();
    const q = new THREE.Quaternion();
    const s = new THREE.Vector3();

    const shadesFor = (atom: Atom) =>
      palettes[Math.min(palettes.length - 1, atom.part ?? 0)];

    model.atoms.forEach((atom, i) => {
      const r = scale * (atom.r ?? 1);
      m.makeScale(r, r, r);
      m.setPosition(atom.p[0], atom.p[1], atom.p[2]);
      atomMesh.setMatrixAt(i, m);
      const shades = shadesFor(atom);
      atomMesh.setColorAt(
        i,
        atom.kind === 1 ? shades.hetero : atom.kind === 2 ? shades.attached : shades.ring,
      );
    });
    atomMesh.count = model.atoms.length;
    atomMesh.instanceMatrix.needsUpdate = true;
    if (atomMesh.instanceColor) atomMesh.instanceColor.needsUpdate = true;

    model.bonds.forEach((bond, i) => {
      a.set(...model.atoms[bond[0]].p);
      b.set(...model.atoms[bond[1]].p);
      dir.subVectors(b, a);
      const len = dir.length() || 0.0001;
      q.setFromUnitVectors(UP, dir.clone().normalize());
      // Double bonds read as a slightly heavier stick rather than two sticks,
      // which stays legible at the scales this model is seen at.
      const thickness = bond[2] === 2 ? bondRadius * 1.6 : bondRadius;
      s.set(thickness, len, thickness);
      m.compose(a.clone().addScaledVector(dir, 0.5), q, s);
      bondMesh.setMatrixAt(i, m);
      bondMesh.setColorAt(i, shadesFor(model.atoms[bond[0]]).bond);
    });
    bondMesh.count = model.bonds.length;
    bondMesh.instanceMatrix.needsUpdate = true;
    if (bondMesh.instanceColor) bondMesh.instanceColor.needsUpdate = true;
  }, [model, scale, bondRadius, palettes]);

  return (
    <group>
      <instancedMesh
        ref={atomsRef}
        args={[SPHERE, undefined, model.atoms.length]}
        frustumCulled={false}
      >
        <meshStandardMaterial
          roughness={0.28}
          metalness={0.08}
          transparent={opacity < 1 || fade !== undefined}
          opacity={opacity}
          envMapIntensity={0.7}
        />
      </instancedMesh>
      <instancedMesh
        ref={bondsRef}
        args={[CYLINDER, undefined, model.bonds.length]}
        frustumCulled={false}
      >
        <meshStandardMaterial
          roughness={0.45}
          metalness={0.05}
          transparent={opacity < 1 || fade !== undefined}
          opacity={opacity}
        />
      </instancedMesh>
    </group>
  );
}
