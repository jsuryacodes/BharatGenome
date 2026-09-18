"use client";

import { useEffect, useMemo, useRef } from "react";
import { useFrame, useThree } from "@react-three/fiber";
import * as THREE from "three";
import { Anchor, WorldNote } from "../label";
import {
  orientStick,
  type ActProps,
  type Palette,
} from "../scene-kit";
import { span, within } from "../timeline";

/**
 * Act III — DNA packaging, the chromosome, and the genome.
 *
 * Chapter 5 (`chromosome`) catches the double helix the previous act leaves
 * behind and wraps it: DNA around histone cores into nucleosomes, the string of
 * nucleosomes coiled into a fibre, the fibre condensed into a chromosome. The
 * coil stays faintly visible over the finished chromosome and only then fades,
 * because the whole point of the chapter is that a chromosome *is* this DNA
 * rather than a different object.
 *
 * The accent band marking the gene from chapter 4 survives every one of those
 * transformations, which is the cheapest way to say "it is still in there".
 *
 * Chapter 6 (`genome`) pulls back to the full set: 23 pairs, centromeres
 * aligned, ordered by length. Lengths and centromere positions come from a
 * table of approximate real values, so the karyogram has the right silhouette;
 * it is a schematic, not a cytogenetic rendering.
 */

const CH = { chromosome: 5, genome: 6 };
const FROM = 4.42;
const TO = CH.genome + 1.38;

/** Nucleosomes in the chromatin chain. Enough to read as a chain, few enough
 *  that each one is still individually legible. */
const BEADS = 14;
/** Which beads carry the gene, kept in accent through every later beat. */
const GENE_BEADS = [7, 8];

const WRAP_TURNS = 1.7;
const WRAP_SEGMENTS = 11;
const WRAP_RADIUS = 0.36;
const LINKER_SEGMENTS = 2;

/**
 * Approximate chromosome length in megabases and the fraction of it that is the
 * short (p) arm. The morphology matters visually: 1, 3, 19 and 20 read as
 * metacentric, 13–15, 21, 22 and Y as acrocentric.
 */
const KARYOTYPE: readonly { name: string; mb: number; p: number }[] = [
  { name: "1", mb: 249, p: 0.5 },
  { name: "2", mb: 242, p: 0.38 },
  { name: "3", mb: 198, p: 0.45 },
  { name: "4", mb: 190, p: 0.26 },
  { name: "5", mb: 182, p: 0.27 },
  { name: "6", mb: 171, p: 0.35 },
  { name: "7", mb: 159, p: 0.38 },
  { name: "8", mb: 145, p: 0.31 },
  { name: "9", mb: 138, p: 0.35 },
  { name: "10", mb: 134, p: 0.3 },
  { name: "11", mb: 135, p: 0.4 },
  { name: "12", mb: 133, p: 0.27 },
  { name: "13", mb: 114, p: 0.16 },
  { name: "14", mb: 107, p: 0.16 },
  { name: "15", mb: 102, p: 0.19 },
  { name: "16", mb: 90, p: 0.4 },
  { name: "17", mb: 83, p: 0.29 },
  { name: "18", mb: 80, p: 0.22 },
  { name: "19", mb: 59, p: 0.44 },
  { name: "20", mb: 64, p: 0.44 },
  { name: "21", mb: 47, p: 0.27 },
  { name: "22", mb: 51, p: 0.29 },
  { name: "X", mb: 156, p: 0.37 },
  { name: "Y", mb: 57, p: 0.18 },
];

/** Longest chromosome, in world units, once the karyotype is laid out. */
const LONGEST = 2.8;
const MB_UNIT = LONGEST / KARYOTYPE[0].mb;
/** Radius of one chromatid arm. Chromosome 1 is about nine times longer than it
 *  is wide, which is roughly the real metaphase proportion. */
const ARM_RADIUS = 0.2;
/** The base capsule has radius 0.5, so this is the X/Z scale for that radius. */
const ARM_WIDTH = ARM_RADIUS * 2;
/** Half the distance between the two sister chromatids. */
const CHROMATID_GAP = ARM_RADIUS * 1.2;
/** Half the distance between the two homologs of a pair. */
const HOMOLOG_GAP = ARM_RADIUS * 1.55;

/** How much bigger the single chromosome is while it is the only thing on stage. */
const HERO_SCALE = 2.5;

/* A capsule with its base on the origin, growing along +Y: one arm of one
   chromatid. Scaling Y gives arm length and scaling X/Z gives width, so a
   single geometry covers every chromosome in the karyogram. */
function armGeometry(round: number): THREE.BufferGeometry {
  const g = new THREE.CapsuleGeometry(0.5, 1, 3, round);
  g.translate(0, 1, 0);
  g.scale(1, 0.5, 1);
  return g;
}

const CORE = new THREE.CylinderGeometry(1, 1, 1, 14, 1);
const ROD = new THREE.CylinderGeometry(1, 1, 1, 6, 1);
const WAIST = new THREE.SphereGeometry(1, 12, 8);

export function PackagingAct({ palette, detail }: ActProps) {
  const root = useRef<THREE.Group>(null);
  const portrait = useThree((s) => s.viewport.aspect) < 1;

  const arm = useMemo(() => armGeometry(detail.round), [detail.round]);

  /** Where each chromosome's centromere sits once the karyogram is laid out.
   *  Four rows of six rather than the two rows of twelve a karyogram is often
   *  printed in: two rows are too wide to sit clear of the chapter panel, and
   *  grouping chromosomes into four rows is standard practice anyway. */
  const slots = useMemo(() => {
    // The same four-by-six grid in both orientations — a karyogram only reads
    // if its rows stay comparable — scaled down on portrait to fit the band
    // above the chapter panel rather than reflowed into more rows.
    const perRow = 6;
    const rows = Math.ceil(KARYOTYPE.length / perRow);
    const pitch = portrait ? 1.18 : 1.8;
    const rowGap = portrait ? 1.95 : 2.9;
    const scale = portrait ? 0.62 : 1;
    return KARYOTYPE.map((_, i) => {
      const row = Math.floor(i / perRow);
      const col = i - row * perRow;
      return {
        x: (col - (perRow - 1) / 2) * pitch,
        y: ((rows - 1) / 2 - row) * rowGap,
        scale,
      };
    });
  }, [portrait]);

  const hero = slots[0];

  return (
    <group ref={root}>
      <Chromatin palette={palette} detail={detail} rootRef={root} />
      <HeroChromosome
        palette={palette}
        detail={detail}
        arm={arm}
        slot={hero}
      />
      <Karyotype palette={palette} arm={arm} slots={slots} />

      <Anchor
        position={[0.85, 3.1, 0]}
        title="Histone"
        body="A protein spool."
        opacity={() => span(4.86, 5.0) * (1 - span(5.12, 5.24))}
      />
      <Anchor
        position={[-1.0, 0.4, 0.5]}
        title="DNA, wrapped"
        side="left"
        opacity={() => span(4.92, 5.06) * (1 - span(5.12, 5.24))}
      />
      <Anchor
        position={[1.0, -2.4, 0]}
        title="Nucleosome"
        body="DNA wound around a histone core."
        opacity={() => span(5.02, 5.16) * (1 - span(5.26, 5.38))}
      />
      <Anchor
        position={[1.1, 1.6, 0]}
        title="Chromatin fibre"
        body="Nucleosomes coiled together."
        opacity={() => span(5.2, 5.36) * (1 - span(5.5, 5.64))}
      />
      <Anchor
        position={[0.65 * HERO_SCALE, 2.2, 0]}
        title="Sister chromatids"
        opacity={() => span(5.72, 5.88) * (1 - span(6.0, 6.14))}
      />
      <Anchor
        position={[-0.6 * HERO_SCALE, 0.1, 0.3]}
        title="Centromere"
        side="left"
        opacity={() => span(5.82, 5.96) * (1 - span(6.0, 6.14))}
      />
      <WorldNote
        position={[0, portrait ? -4.6 : -5.4, 0]}
        opacity={() => span(6.62, 6.78) * (1 - span(7.06, 7.2))}
      >
        23 pairs — one of each pair from each parent
      </WorldNote>
    </group>
  );
}

/* ------------------------------------------------------------------ chromatin
   Beads on a string, then a coil. The DNA is drawn as short rods rather than a
   tube so the whole path can be recomputed every frame, which is what lets the
   chain morph from extended to coiled instead of cutting between two models. */

interface Bead {
  extended: THREE.Vector3;
  coiled: THREE.Vector3;
  axis: THREE.Vector3;
  u: THREE.Vector3;
  v: THREE.Vector3;
  quaternion: THREE.Quaternion;
}

const UP = new THREE.Vector3(0, 1, 0);

function Chromatin({
  palette,
  detail,
  rootRef,
}: {
  palette: Palette;
  detail: ActProps["detail"];
  rootRef: React.RefObject<THREE.Group | null>;
}) {
  const cores = useRef<THREE.InstancedMesh>(null);
  const strand = useRef<THREE.InstancedMesh>(null);

  const beads = useMemo<Bead[]>(() => {
    /* Extended: a gentle zig over roughly the height the helix occupied, so the
       handoff reads as the same molecule seen at a coarser scale.
       Coiled: a solenoid of about two turns — the classic next level up. */
    const extendedStep = 8.6 / (BEADS - 1);
    const coiledHeight = 5.4;
    return Array.from({ length: BEADS }, (_, i) => {
      const centred = i - (BEADS - 1) / 2;
      const axis = new THREE.Vector3(
        Math.sin(i * 1.15),
        0.3,
        Math.cos(i * 1.15),
      ).normalize();
      const u = new THREE.Vector3();
      const v = new THREE.Vector3();
      // Any pair of vectors perpendicular to the spool axis will do; they only
      // have to be consistent so the wrap does not jitter between frames.
      u.set(axis.z, 0, -axis.x);
      if (u.lengthSq() < 1e-4) u.set(1, 0, 0);
      u.normalize();
      v.crossVectors(axis, u).normalize();
      const angle = (i / BEADS) * Math.PI * 2 * 2.1;
      return {
        extended: new THREE.Vector3(
          Math.sin(i * 0.55) * 0.42,
          centred * extendedStep,
          Math.cos(i * 0.55) * 0.42,
        ),
        coiled: new THREE.Vector3(
          Math.sin(angle) * 0.92,
          (centred / (BEADS - 1)) * coiledHeight,
          Math.cos(angle) * 0.92,
        ),
        axis,
        u,
        v,
        quaternion: new THREE.Quaternion().setFromUnitVectors(UP, axis),
      };
    });
  }, []);

  const rodCapacity = BEADS * (WRAP_SEGMENTS + LINKER_SEGMENTS);

  const scratch = useMemo(
    () => ({
      centre: new THREE.Vector3(),
      a: new THREE.Vector3(),
      b: new THREE.Vector3(),
      dir: new THREE.Vector3(),
      matrix: new THREE.Matrix4(),
      scale: new THREE.Vector3(),
      color: new THREE.Color(),
      holder: new THREE.Object3D(),
      positions: beads.map(() => new THREE.Vector3()),
      wrapStart: beads.map(() => new THREE.Vector3()),
      wrapEnd: beads.map(() => new THREE.Vector3()),
    }),
    [beads],
  );

  const colors = useMemo(
    () => ({
      core: palette.global.clone().lerp(palette.muted, 0.35),
      dna: palette.muted.clone().lerp(palette.fg, 0.3),
      gene: palette.accent.clone(),
    }),
    [palette],
  );

  /** Point on the wrap of bead `i` at turn fraction `f` (0..WRAP_TURNS). */
  const wrapPoint = (i: number, f: number, out: THREE.Vector3) => {
    const bead = beads[i];
    const theta = f * Math.PI * 2;
    const glide = (f / WRAP_TURNS - 0.5) * 0.24;
    return out
      .copy(scratch.positions[i])
      .addScaledVector(bead.u, Math.cos(theta) * WRAP_RADIUS)
      .addScaledVector(bead.v, Math.sin(theta) * WRAP_RADIUS)
      .addScaledVector(bead.axis, glide);
  };

  useFrame(() => {
    const group = rootRef.current;
    if (group) {
      const on = within(FROM, TO);
      if (group.visible !== on) group.visible = on;
      if (!on) return;
    }

    const presence = span(4.74, 5.02) * (1 - span(5.34, 5.62));
    const coil = span(5.04, 5.46);

    const coreMesh = cores.current;
    const strandMesh = strand.current;
    if (!coreMesh || !strandMesh) return;

    coreMesh.visible = presence > 0.02;
    strandMesh.visible = presence > 0.02;
    (coreMesh.material as THREE.Material).opacity = presence;
    (strandMesh.material as THREE.Material).opacity = presence;
    if (!coreMesh.visible) return;

    // Histone cores.
    beads.forEach((bead, i) => {
      scratch.positions[i].lerpVectors(bead.extended, bead.coiled, coil);
      scratch.scale.set(0.3, 0.2, 0.3);
      scratch.matrix.compose(scratch.positions[i], bead.quaternion, scratch.scale);
      coreMesh.setMatrixAt(i, scratch.matrix);
      coreMesh.setColorAt(
        i,
        GENE_BEADS.includes(i) ? colors.gene : colors.core,
      );
    });
    coreMesh.count = BEADS;
    coreMesh.instanceMatrix.needsUpdate = true;
    if (coreMesh.instanceColor) coreMesh.instanceColor.needsUpdate = true;

    // The DNA: WRAP_TURNS around each core, then a linker on to the next.
    let r = 0;
    for (let i = 0; i < BEADS; i++) {
      const gene = GENE_BEADS.includes(i);
      for (let s = 0; s < WRAP_SEGMENTS; s++) {
        const f0 = (s / WRAP_SEGMENTS) * WRAP_TURNS;
        const f1 = ((s + 1) / WRAP_SEGMENTS) * WRAP_TURNS;
        wrapPoint(i, f0, scratch.a);
        wrapPoint(i, f1, scratch.b);
        if (s === 0) scratch.wrapStart[i].copy(scratch.a);
        if (s === WRAP_SEGMENTS - 1) scratch.wrapEnd[i].copy(scratch.b);
        strandMesh.setMatrixAt(
          r,
          orientStick(scratch.holder, scratch.a, scratch.b, 0.05, scratch.dir),
        );
        strandMesh.setColorAt(r, gene ? colors.gene : colors.dna);
        r++;
      }
    }
    for (let i = 0; i < BEADS - 1; i++) {
      const gene = GENE_BEADS.includes(i) && GENE_BEADS.includes(i + 1);
      for (let s = 0; s < LINKER_SEGMENTS; s++) {
        scratch.a.lerpVectors(
          scratch.wrapEnd[i],
          scratch.wrapStart[i + 1],
          s / LINKER_SEGMENTS,
        );
        scratch.b.lerpVectors(
          scratch.wrapEnd[i],
          scratch.wrapStart[i + 1],
          (s + 1) / LINKER_SEGMENTS,
        );
        strandMesh.setMatrixAt(
          r,
          orientStick(scratch.holder, scratch.a, scratch.b, 0.045, scratch.dir),
        );
        strandMesh.setColorAt(r, gene ? colors.gene : colors.dna);
        r++;
      }
    }
    strandMesh.count = r;
    strandMesh.instanceMatrix.needsUpdate = true;
    if (strandMesh.instanceColor) strandMesh.instanceColor.needsUpdate = true;
  });

  return (
    <group>
      <instancedMesh
        ref={cores}
        args={[CORE, undefined, BEADS]}
        frustumCulled={false}
      >
        <meshStandardMaterial
          roughness={0.45}
          metalness={0.04}
          transparent
          opacity={0}
          envMapIntensity={detail.tier === "low" ? 0.35 : 0.6}
        />
      </instancedMesh>
      <instancedMesh
        ref={strand}
        args={[ROD, undefined, rodCapacity]}
        frustumCulled={false}
      >
        <meshStandardMaterial
          roughness={0.38}
          metalness={0.08}
          transparent
          opacity={0}
          envMapIntensity={0.6}
        />
      </instancedMesh>
    </group>
  );
}

/* ----------------------------------------------------------- one chromosome */

interface Slot {
  x: number;
  y: number;
  scale: number;
}

/**
 * Chromosome 1, homolog A. It is a real group rather than an instance because
 * it carries three things the other forty-five do not: the gene band, the
 * surface coil that shows what it is made of, and a journey from centre stage
 * into its slot in the karyogram.
 */
function HeroChromosome({
  palette,
  detail,
  arm,
  slot,
}: {
  palette: Palette;
  detail: ActProps["detail"];
  arm: THREE.BufferGeometry;
  slot: Slot;
}) {
  const group = useRef<THREE.Group>(null);
  const coil = useRef<THREE.InstancedMesh>(null);
  const band = useRef<THREE.Group>(null);

  const shape = useMemo(() => {
    const chromosome = KARYOTYPE[0];
    const total = chromosome.mb * MB_UNIT;
    return { p: total * chromosome.p, q: total * (1 - chromosome.p) };
  }, []);

  /** The coil wound over the chromatid surface, generated once. */
  const coilSteps = useMemo(() => {
    const steps = Math.max(36, Math.round(detail.coil / 4));
    return Array.from({ length: steps }, (_, i) => i / (steps - 1));
  }, [detail.coil]);

  const scratch = useMemo(
    () => ({
      a: new THREE.Vector3(),
      b: new THREE.Vector3(),
      dir: new THREE.Vector3(),
      holder: new THREE.Object3D(),
    }),
    [],
  );

  const colors = useMemo(
    () => ({
      body: palette.muted.clone().lerp(palette.fg, 0.3),
      waist: palette.muted.clone().lerp(palette.fg, 0.15),
      // The coil is the DNA itself, so it keeps the DNA's neutral tone rather
      // than the blue that means "reference" everywhere else in the journey.
      coil: palette.muted.clone().lerp(palette.fg, 0.25),
    }),
    [palette],
  );

  /** Point on the coil at fraction `f` of the chromatid, on side `side`. */
  const coilPoint = (f: number, side: number, out: THREE.Vector3) => {
    const y = -shape.q + f * (shape.p + shape.q);
    const theta = f * Math.PI * 2 * 7;
    return out.set(
      side * CHROMATID_GAP + Math.sin(theta) * ARM_RADIUS * 1.08,
      y,
      Math.cos(theta) * ARM_RADIUS * 1.08,
    );
  };

  useFrame(() => {
    const node = group.current;
    if (!node) return;

    const solid = span(5.42, 5.74);
    const travel = span(6.05, 6.58);
    const leave = span(7.02, 7.34);
    const presence = solid * (1 - leave);

    node.visible = presence > 0.02;
    if (!node.visible) return;

    const scale =
      THREE.MathUtils.lerp(HERO_SCALE, slot.scale, travel) * (1 - leave * 0.88);
    node.scale.setScalar(scale);
    node.position.set(slot.x * travel, slot.y * travel, 0);

    node.traverse((child) => {
      const mesh = child as THREE.Mesh;
      if (mesh.material && !Array.isArray(mesh.material)) {
        (mesh.material as THREE.Material).opacity = presence;
      }
    });


    const coilMesh = coil.current;
    if (coilMesh) {
      // The coil lingers over the solid chromosome and then fades: the student
      // sees the packaging become the structure before it disappears.
      const shown = solid * (1 - span(5.96, 6.34));
      (coilMesh.material as THREE.Material).opacity = shown * 0.75;
      coilMesh.visible = shown > 0.03;
      if (coilMesh.visible) {
        let i = 0;
        for (const side of [-1, 1]) {
          for (let s = 0; s < coilSteps.length - 1; s++) {
            coilPoint(coilSteps[s], side, scratch.a);
            coilPoint(coilSteps[s + 1], side, scratch.b);
            coilMesh.setMatrixAt(
              i++,
              orientStick(scratch.holder, scratch.a, scratch.b, 0.018, scratch.dir),
            );
          }
        }
        coilMesh.count = i;
        coilMesh.instanceMatrix.needsUpdate = true;
      }
    }
  });

  const geneCentre = -shape.q * 0.45;

  return (
    <group ref={group}>
      {[-1, 1].map((side) => (
        <group key={side} position={[side * CHROMATID_GAP, 0, 0]}>
          <mesh geometry={arm} scale={[ARM_WIDTH, shape.p, ARM_WIDTH]}>
            <meshStandardMaterial
              color={colors.body}
              roughness={0.42}
              metalness={0.05}
              transparent
              opacity={0}
              envMapIntensity={0.55}
            />
          </mesh>
          <mesh
            geometry={arm}
            scale={[ARM_WIDTH, shape.q, ARM_WIDTH]}
            rotation={[Math.PI, 0, 0]}
          >
            <meshStandardMaterial
              color={colors.body}
              roughness={0.42}
              metalness={0.05}
              transparent
              opacity={0}
              envMapIntensity={0.55}
            />
          </mesh>
        </group>
      ))}

      <mesh geometry={WAIST} scale={[CHROMATID_GAP + ARM_RADIUS * 0.28, 0.07, ARM_RADIUS * 0.62]}>
        <meshStandardMaterial
          color={colors.waist}
          roughness={0.5}
          transparent
          opacity={0}
        />
      </mesh>

      {/* The gene, still a region of this same DNA. */}
      <mesh ref={band} position={[0, geneCentre, 0]}>
        <boxGeometry args={[0.52, 0.17, 0.26]} />
        <meshStandardMaterial
          color={palette.accent}
          roughness={0.35}
          metalness={0.05}
          transparent
          opacity={0}
          emissive={palette.accent}
          emissiveIntensity={0.2}
        />
      </mesh>

      <instancedMesh
        ref={coil}
        args={[ROD, undefined, coilSteps.length * 2]}
        frustumCulled={false}
      >
        <meshStandardMaterial
          color={colors.coil}
          roughness={0.4}
          transparent
          opacity={0}
          depthWrite={false}
        />
      </instancedMesh>

      <Anchor
        position={[0.62, geneCentre, 0.3]}
        title="The gene is still in here"
        body="A region of this same DNA."
        tone="accent"
        opacity={() => span(5.9, 6.06) * (1 - span(6.42, 6.58))}
      />
      <Anchor
        position={[0.5, shape.p * 0.8, 0]}
        title="Chromosome 1"
        opacity={() => span(6.66, 6.82) * (1 - span(7.06, 7.2))}
      />
    </group>
  );
}

/* -------------------------------------------------------------- the karyotype
   The other forty-five chromosomes, as four arm instances each: two chromatids
   × a p arm and a q arm. Splitting by arm rather than scaling one whole-
   chromosome mesh is what gives every chromosome its own centromere position. */

function Karyotype({
  palette,
  arm,
  slots,
}: {
  palette: Palette;
  arm: THREE.BufferGeometry;
  slots: Slot[];
}) {
  const arms = useRef<THREE.InstancedMesh>(null);
  const waists = useRef<THREE.InstancedMesh>(null);

  /** Every chromosome except the hero: pair 1's second homolog, then 2–22, X, Y. */
  const bodies = useMemo(() => {
    const list: { slot: Slot; offset: number; p: number; q: number; index: number }[] = [];
    KARYOTYPE.forEach((chromosome, index) => {
      const total = chromosome.mb * MB_UNIT;
      const p = total * chromosome.p;
      const q = total * (1 - chromosome.p);
      const homologs: number[] = index === 0 ? [1] : [-1, 1];
      homologs.forEach((homolog) => {
        list.push({
          slot: slots[index],
          offset: homolog * HOMOLOG_GAP,
          p,
          q,
          index,
        });
      });
    });
    return list;
  }, [slots]);

  const scratch = useMemo(
    () => ({
      position: new THREE.Vector3(),
      quaternion: new THREE.Quaternion(),
      flipped: new THREE.Quaternion().setFromAxisAngle(
        new THREE.Vector3(1, 0, 0),
        Math.PI,
      ),
      scale: new THREE.Vector3(),
      matrix: new THREE.Matrix4(),
    }),
    [],
  );

  const bodyColor = useMemo(
    () => palette.muted.clone().lerp(palette.fg, 0.3),
    [palette],
  );
  const waistColor = useMemo(
    () => palette.muted.clone().lerp(palette.bg, 0.25),
    [palette],
  );

  const written = useRef(false);

  // The layout only changes on an orientation change, so it is written once and
  // then left alone rather than recomputed every frame.
  useEffect(() => {
    written.current = false;
  }, [bodies]);

  useFrame(() => {
    const armMesh = arms.current;
    const waistMesh = waists.current;
    if (!armMesh || !waistMesh) return;

    const arrive = span(6.12, 6.66);
    const leave = span(7.02, 7.34);
    const presence = arrive * (1 - leave);

    armMesh.visible = presence > 0.02;
    waistMesh.visible = presence > 0.02;
    (armMesh.material as THREE.Material).opacity = presence;
    (waistMesh.material as THREE.Material).opacity = presence;
    if (!armMesh.visible) return;

    // Slots are static; the group only needs writing once, then it fades.
    if (written.current) return;
    let a = 0;
    bodies.forEach((body, b) => {
      const x = body.slot.x + body.offset * body.slot.scale;
      const s = body.slot.scale;
      scratch.scale.set(ARM_WIDTH * s, body.p * s, ARM_WIDTH * s);
      scratch.position.set(x, body.slot.y, 0);
      scratch.matrix.compose(scratch.position, scratch.quaternion, scratch.scale);
      armMesh.setMatrixAt(a++, scratch.matrix);
      scratch.scale.set(ARM_WIDTH * s, body.q * s, ARM_WIDTH * s);
      scratch.matrix.compose(scratch.position, scratch.flipped, scratch.scale);
      armMesh.setMatrixAt(a++, scratch.matrix);

      scratch.scale.set(ARM_RADIUS * 1.5 * s, 0.09 * s, ARM_RADIUS * 1.2 * s);
      scratch.matrix.compose(scratch.position, scratch.quaternion, scratch.scale);
      waistMesh.setMatrixAt(b, scratch.matrix);
    });
    armMesh.count = a;
    waistMesh.count = bodies.length;
    armMesh.instanceMatrix.needsUpdate = true;
    waistMesh.instanceMatrix.needsUpdate = true;
    written.current = true;
  });

  return (
    <group>
      <instancedMesh
        ref={arms}
        args={[arm, undefined, bodies.length * 2]}
        frustumCulled={false}
      >
        <meshStandardMaterial
          color={bodyColor}
          roughness={0.42}
          metalness={0.05}
          transparent
          opacity={0}
          envMapIntensity={0.55}
        />
      </instancedMesh>
      <instancedMesh
        ref={waists}
        args={[WAIST, undefined, bodies.length]}
        frustumCulled={false}
      >
        <meshStandardMaterial
          color={waistColor}
          roughness={0.5}
          transparent
          opacity={0}
        />
      </instancedMesh>
    </group>
  );
}
