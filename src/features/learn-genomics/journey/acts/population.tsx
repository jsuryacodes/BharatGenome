"use client";

import { useLayoutEffect, useMemo, useRef } from "react";
import { useFrame, useThree } from "@react-three/fiber";
import * as THREE from "three";
import { createPersonGeometry, gridCell } from "../figure";
import { Anchor, LetterPlate, WorldNote } from "../label";
import { lerp, rand, smoothstep, type ActProps } from "../scene-kit";
import { pulse, span, within } from "../timeline";

/* ===========================================================================
   Population → allele frequency → populations differ.

   Three chapters told with one crowd. Every figure is the same featureless
   glyph at the same size; the only thing that ever distinguishes one person
   from another here is which allele they carry, because a population is a
   grouping a study chose and not something anyone can see.

   The bar chart is built out of the individuals first and only then abstracted
   into bars, so "60%" arrives as a count of people rather than as a number
   from nowhere. Every number on stage is invented for teaching, and says so.
   =========================================================================== */

/** Chapters this act owns. */
const CH = { population: 11, frequency: 12, differ: 13 };
/** Stage window. The previous act clears by 11.2; the next one opens at 13.6. */
const FROM = 10.55;
const TO = 14.35;

/** The subset that carries the frequency reading. Fixed at every device tier,
 *  so "60 in 100" is literally countable on screen. */
const COHORT = 100;
/** Illustrative split of the cohort at one position: 60 carry A, 40 carry G. */
const A_COUNT = 60;

/** Illustrative frequency of the A allele at one position, per population. */
const POPS = [
  { label: "Population 1 · A 60%", a: 0.6 },
  { label: "Population 2 · A 80%", a: 0.8 },
  { label: "Population 3 · A 35%", a: 0.35 },
] as const;
/** Where this allele happens to be most common. Marked, not ranked. */
const TOP_POP = 1;

/* One box mesh draws the chart frame, the guide, the marker and every bar.
   Fixed instance slots keep the per-frame writes readable. */
const B = {
  baseline: 0,
  hundred: 1,
  /** Vertical guide over the one individual picked out in chapter 11. */
  guide: 2,
  /** Accent rule under the population where the allele is most common. */
  mark: 3,
  /** The "one position" marker: a stretch of sequence, and the position on it. */
  rule: 4,
  tick: 5,
  /** 3 populations × 2 alleles. */
  bars: 6,
} as const;
const BOX_COUNT = B.bars + 6;

/* Shared at module scope, like the other journey geometries: one glyph and one
   unit box serve the whole act. The glyph is kept at its cheapest detail at
   every tier — there can be 240 of it, and it has no features worth resolving. */
const PERSON = createPersonGeometry("low");
const BOX = new THREE.BoxGeometry(1, 1, 1);

type P3 = readonly [number, number, number];
/** Everything in this act is composed on the z = 0 plane. */
const at = (x: number, y: number): P3 => [x, y, 0];

/** Writes one axis-aligned box instance. Module scope: no per-frame closure. */
function setBox(
  mesh: THREE.InstancedMesh,
  m: THREE.Matrix4,
  i: number,
  x: number,
  y: number,
  z: number,
  sx: number,
  sy: number,
  sz: number,
) {
  m.makeScale(sx, sy, sz);
  m.setPosition(x, y, z);
  mesh.setMatrixAt(i, m);
}

export function PopulationAct({ palette, detail, letters }: ActProps) {
  const root = useRef<THREE.Group>(null);
  const people = useRef<THREE.InstancedMesh>(null);
  const boxes = useRef<THREE.InstancedMesh>(null);
  const peopleMat = useRef<THREE.MeshStandardMaterial>(null);
  const boxMat = useRef<THREE.MeshStandardMaterial>(null);

  const portrait = useThree((s) => s.viewport.aspect) < 1;

  /* ------------------------------------------------------------------ layout
     Three poses per cohort member — field, grid, bar — plus the chart frame,
     precomputed once per orientation and device budget.

     `along` is the axis a bar grows on, `across` the axis it is thick on and
     that separates alleles and populations. On landscape the bars stand up and
     the populations sit side by side; on portrait, where width is the binding
     constraint, the bars lie down and the populations stack vertically. Both
     share one baseline and one 100% length, which is the honest requirement. */
  const layout = useMemo(() => {
    const total = Math.max(COHORT, detail.people);

    /* --- the field (chapter 11): a wide, shallow crowd on the ground plane.
       The footprint is fixed; the tier only changes how densely it is filled,
       so the composition is the same shape on every device. */
    const fieldW = portrait ? 13 : 24;
    const cols = Math.max(4, Math.round((portrait ? 9 : 16) * Math.sqrt(total / COHORT)));
    const rows = Math.ceil(total / cols);
    const cellCount = cols * rows;
    const cell = fieldW / cols;
    const fieldScale = 0.8;

    /* The cohort is instances 0..99, so `count` can be cut to 100 once the rest
       of the field has gone. Spreading those 100 evenly across the field's
       cells stops them reading as the front rows. */
    const cellOf = new Int32Array(total);
    const taken = new Uint8Array(cellCount);
    for (let k = 0; k < COHORT; k++) {
      const c = Math.round((k * (cellCount - 1)) / (COHORT - 1));
      cellOf[k] = c;
      taken[c] = 1;
    }
    let free = 0;
    for (let i = COHORT; i < total; i++) {
      while (taken[free]) free++;
      cellOf[i] = free;
      taken[free] = 1;
    }

    const field = new Float32Array(total * 3);
    const jitter = new Float32Array(total);
    for (let i = 0; i < total; i++) {
      const c = cellOf[i];
      const col = c % cols;
      const row = Math.floor(c / cols);
      // Half-cell row offset plus a little noise: a crowd, not a lattice.
      const skew = row % 2 === 0 ? -cell * 0.25 : cell * 0.25;
      field[i * 3] =
        (col - (cols - 1) / 2) * cell + skew + (rand(i * 3 + 1) - 0.5) * cell * 0.2;
      field[i * 3 + 1] = 0;
      field[i * 3 + 2] =
        (row - (rows - 1) / 2) * cell + (rand(i * 3 + 2) - 0.5) * cell * 0.2;
      jitter[i] = rand(i);
    }

    /* The one individual picked out in chapter 11: whoever happens to stand
       near the front of the crowd and a little right of centre, so the guide
       above them is not drawn through anybody else. */
    const wantX = portrait ? 1.2 : 2.2;
    const wantZ = ((rows - 1) / 2) * cell - cell;
    let picked = 0;
    let best = Infinity;
    for (let k = 0; k < COHORT; k++) {
      const d = Math.abs(field[k * 3] - wantX) * 0.7 + Math.abs(field[k * 3 + 2] - wantZ);
      if (d < best) {
        best = d;
        picked = k;
      }
    }

    /* --- the 10 × 10 grid (chapter 12), filled bottom-up so that the 60 who
       carry A already read as a proportion before any bar exists. */
    // Portrait has to clear the chapter panel along the bottom, so ten rows of
    // people have to fit in roughly half the viewport rather than all of it.
    const gridCol = portrait ? 0.72 : 0.95;
    const gridRow = portrait ? 0.82 : 1.1;
    const gridScale = portrait ? 0.72 : 1.0;
    const grid = new Float32Array(COHORT * 3);
    for (let k = 0; k < COHORT; k++) {
      const { col, row } = gridCell(k, COHORT, 10);
      grid[k * 3] = (col - 4.5) * gridCol;
      grid[k * 3 + 1] = (row - 4.5) * gridRow - gridScale / 2;
      grid[k * 3 + 2] = 0;
    }

    /* --- the chart. `thick` is how many people stand across one bar, which is
       what makes 100 individuals equal a round 100% length. */
    const thick = portrait ? 4 : 5;
    const layerStep = portrait ? 0.44 : 0.5;
    const laneStep = portrait ? 0.42 : 0.44;
    const barScale = 0.5;
    /** World length of 100%. Identical for every population, by construction. */
    const full = (COHORT / thick) * layerStep;
    const barThick = thick * laneStep;
    const innerGap = portrait ? 0.35 : 0.5;
    const groupSize = 2 * barThick + innerGap;
    const pitch = groupSize + (portrait ? 0.95 : 1.3);
    const axisHalf = pitch + groupSize / 2 + (portrait ? 0.6 : 0.5);
    /** Where every bar starts. One baseline for all three populations. */
    const base = portrait ? -5.6 : -5.0;
    /** Portrait stacks population 1 at the top, so across runs downward. */
    const acrossDir = portrait ? -1 : 1;
    const alleleGap = (barThick + innerGap) / 2;

    /* Across-offset of each population in the 1-, 2- and 3-population layouts.
       A population absent from a layout is parked at the slot it will arrive
       in, so it grows in place instead of sliding in from somewhere. */
    const slot = new Float32Array([
      0, -pitch / 2, -pitch,
      pitch / 2, pitch / 2, 0,
      pitch, pitch, pitch,
    ]);
    const freq = new Float32Array(6);
    for (let p = 0; p < 3; p++) {
      freq[p * 2] = POPS[p].a;
      freq[p * 2 + 1] = 1 - POPS[p].a;
    }

    /* --- the bar made of people (chapter 12), for the single centred
       population, i.e. the one-population layout. */
    const bar = new Float32Array(COHORT * 3);
    for (let k = 0; k < COHORT; k++) {
      const isA = k < A_COUNT;
      const within = isA ? k : k - A_COUNT;
      const layer = Math.floor(within / thick);
      const lane = within % thick;
      const across =
        ((isA ? -alleleGap : alleleGap) + (lane - (thick - 1) / 2) * laneStep) * acrossDir;
      if (portrait) {
        bar[k * 3] = base + (layer + 0.5) * layerStep;
        bar[k * 3 + 1] = across - barScale / 2;
      } else {
        bar[k * 3] = across;
        bar[k * 3 + 1] = base + layer * layerStep;
      }
      bar[k * 3 + 2] = 0;
    }

    /* The marker that says "one position" clears the tallest possible bar on
       landscape and the whole stack of populations on portrait. */
    const markerX = portrait ? base + full / 2 : 0;
    const markerY = portrait ? axisHalf + 1.4 : base + full + 0.85;
    const footY = portrait ? -(axisHalf + 0.75) : -6.6;

    return {
      total,
      field,
      jitter,
      fieldScale,
      picked,
      pickX: field[picked * 3],
      pickY: fieldScale,
      pickZ: field[picked * 3 + 2],
      grid,
      gridScale,
      bar,
      barScale,
      base,
      full,
      barThick,
      barDepth: 0.55,
      axisSpan: axisHalf * 2,
      groupSize,
      alleleGap,
      acrossDir,
      slot,
      freq,
      markAcross: slot[TOP_POP * 3 + 2] * acrossDir,
      markerX,
      markerY,
      notes: {
        count: at(0, portrait ? 5.8 : 6.3),
        /** One footnote slot, two texts in sequence — never both at once. */
        foot: portrait ? at(base, footY) : at(0, footY),
        aPct: portrait
          ? at(base + full * 0.6 + 1.2, alleleGap - 0.1)
          : at(-alleleGap, base + full * 0.6 + 0.9),
        gPct: portrait
          ? at(base + full * 0.4 + 1.2, -alleleGap + 0.1)
          : at(alleleGap, base + full * 0.4 + 0.9),
        hundred: portrait
          ? at(base + full, footY)
          : at(-(axisHalf - 0.9), base + full - 0.55),
        pop: [0, 1, 2].map((p) =>
          portrait
            ? at(base, slot[p * 3 + 2] * acrossDir + groupSize / 2 + 0.32)
            : at(slot[p * 3 + 2], base - 0.78),
        ),
      },
    };
  }, [portrait, detail.people]);

  /* Colour carries meaning and nothing else: neutral while a person is only a
     member of a group, allele colour once the position is being read, accent
     only on whatever is in focus. */
  const ink = useMemo(
    () => ({
      neutral: palette.muted.clone().lerp(palette.fg, 0.35),
      a: palette.base.A.clone(),
      g: palette.base.G.clone(),
      accent: palette.accent.clone(),
      frame: palette.border.clone(),
      sequence: palette.muted.clone(),
    }),
    [palette],
  );

  const scratch = useMemo(
    () => ({ m: new THREE.Matrix4(), col: new THREE.Color() }),
    [],
  );

  /* Instance colours: the boxes never change theirs, and the crowd needs a
     sane one before its first frame. */
  useLayoutEffect(() => {
    const frame = boxes.current;
    const crowd = people.current;
    if (frame) {
      frame.setColorAt(B.baseline, ink.frame);
      frame.setColorAt(B.hundred, ink.frame);
      frame.setColorAt(B.guide, ink.accent);
      frame.setColorAt(B.mark, ink.accent);
      frame.setColorAt(B.rule, ink.sequence);
      frame.setColorAt(B.tick, ink.accent);
      for (let p = 0; p < 3; p++) {
        frame.setColorAt(B.bars + p * 2, ink.a);
        frame.setColorAt(B.bars + p * 2 + 1, ink.g);
      }
      if (frame.instanceColor) frame.instanceColor.needsUpdate = true;
    }
    if (crowd) {
      for (let i = 0; i < layout.total; i++) crowd.setColorAt(i, ink.neutral);
      if (crowd.instanceColor) crowd.instanceColor.needsUpdate = true;
    }
  }, [ink, layout.total]);

  useFrame(() => {
    const g = root.current;
    if (!g) return;
    const on = within(FROM, TO);
    if (g.visible !== on) g.visible = on;
    if (!on) return;

    const crowd = people.current;
    const frame = boxes.current;
    if (!crowd || !frame) return;

    const appear = span(FROM, CH.population + 0.3);
    const pick = pulse(CH.population + 0.2, CH.population + 0.9, 0.3);
    const toGrid = span(CH.frequency, CH.frequency + 0.55);
    const toBar = span(CH.frequency + 0.5, CH.frequency + 0.9);
    const crowdOut = span(CH.frequency + 0.82, CH.frequency + 1.06);
    const axis = span(CH.frequency + 0.45, CH.frequency + 0.75);
    // One growth driver per population, and one spread driver per layout step.
    const grow1 = span(CH.frequency + 0.82, CH.frequency + 1.02);
    const grow2 = span(CH.frequency + 1.02, CH.frequency + 1.25);
    const grow3 = span(CH.differ + 0.3, CH.differ + 0.6);
    const two = span(CH.frequency + 0.98, CH.frequency + 1.2);
    const three = span(CH.differ + 0.25, CH.differ + 0.5);
    const marker = span(CH.differ + 0.4, CH.differ + 0.68);
    const mark = span(CH.differ + 0.5, CH.differ + 0.78);
    const fade = 1 - span(CH.differ + 1.0, TO);

    // The handoff: the whole composition recedes and fades as one object.
    g.scale.setScalar(Math.max(0.0001, fade));
    if (peopleMat.current) peopleMat.current.opacity = fade;
    if (boxMat.current) boxMat.current.opacity = fade;

    const m = scratch.m;
    const col = scratch.col;

    for (let i = 0; i < layout.total; i++) {
      const o = i * 3;
      // Per-index delay, so a mass movement reads as organic, not mechanical.
      const d = layout.jitter[i] * 0.45;
      const rise = smoothstep(d, d + 0.55, appear);
      let x = layout.field[o];
      let y = layout.field[o + 1] - (1 - rise) * 0.9;
      let z = layout.field[o + 2];
      let s = layout.fieldScale * rise;
      let tint = 0;

      if (i < COHORT) {
        tint = smoothstep(d, d + 0.55, toGrid);
        x = lerp(x, layout.grid[o], tint);
        y = lerp(y, layout.grid[o + 1], tint);
        z = lerp(z, layout.grid[o + 2], tint);
        s = lerp(s, layout.gridScale, tint);
        const b = smoothstep(d * 0.5, d * 0.5 + 0.6, toBar);
        x = lerp(x, layout.bar[o], b);
        y = lerp(y, layout.bar[o + 1], b);
        z = lerp(z, layout.bar[o + 2], b);
        s = lerp(s, layout.barScale, b);
        // The people hand the bar over to a solid one and step out.
        s *= 1 - crowdOut;
      } else {
        // Everyone outside the fixed 100 steps back rather than being recoloured.
        s *= 1 - smoothstep(d, d + 0.55, toGrid);
      }

      m.makeScale(s, s, s);
      m.setPosition(x, y, z);
      crowd.setMatrixAt(i, m);

      col.copy(ink.neutral).lerp(i < A_COUNT ? ink.a : ink.g, tint);
      if (i === layout.picked) col.lerp(ink.accent, pick);
      crowd.setColorAt(i, col);
    }
    /* Cut back to the cohort only once the others have fully shrunk away — the
       tail of the array is exactly the part that left. */
    crowd.count = toGrid > 0.999 ? COHORT : layout.total;
    crowd.instanceMatrix.needsUpdate = true;
    if (crowd.instanceColor) crowd.instanceColor.needsUpdate = true;

    /* The frame opens from the centre and spans all three populations from the
       start: the scale is stated before there is any data to fill it. */
    const axisLen = layout.axisSpan * axis;
    if (portrait) {
      setBox(frame, m, B.baseline, layout.base, 0, 0, 0.06, axisLen, 0.5);
      setBox(frame, m, B.hundred, layout.base + layout.full, 0, 0, 0.045, axisLen, 0.45);
      setBox(frame, m, B.mark, layout.base - 0.17, layout.markAcross, 0, 0.14, layout.groupSize * mark, 0.5);
    } else {
      setBox(frame, m, B.baseline, 0, layout.base, 0, axisLen, 0.06, 0.5);
      setBox(frame, m, B.hundred, 0, layout.base + layout.full, 0, axisLen, 0.045, 0.45);
      setBox(frame, m, B.mark, layout.markAcross, layout.base - 0.17, 0, layout.groupSize * mark, 0.14, 0.5);
    }

    const guide = 2.2 * pick;
    setBox(frame, m, B.guide, layout.pickX, layout.pickY + guide / 2, layout.pickZ, 0.035, guide, 0.035);

    setBox(frame, m, B.rule, layout.markerX, layout.markerY, 0, 4.4 * marker, 0.05, 0.4);
    setBox(frame, m, B.tick, layout.markerX + 0.35, layout.markerY, 0, 0.12, 0.5 * marker, 0.42);

    for (let p = 0; p < 3; p++) {
      const grow = p === 0 ? grow1 : p === 1 ? grow2 : grow3;
      const centre =
        lerp(
          lerp(layout.slot[p * 3], layout.slot[p * 3 + 1], two),
          layout.slot[p * 3 + 2],
          three,
        ) * layout.acrossDir;
      for (let j = 0; j < 2; j++) {
        const h = layout.full * layout.freq[p * 2 + j] * grow;
        const across = centre + (j === 0 ? -layout.alleleGap : layout.alleleGap) * layout.acrossDir;
        const i = B.bars + p * 2 + j;
        if (portrait) {
          setBox(frame, m, i, layout.base + h / 2, across, 0, h, layout.barThick, layout.barDepth);
        } else {
          setBox(frame, m, i, across, layout.base + h / 2, 0, layout.barThick, h, layout.barDepth);
        }
      }
    }
    frame.instanceMatrix.needsUpdate = true;
  });

  const n = layout.notes;
  const align = portrait ? "left" : "center";
  /** The two allele glyphs on the marker share one fade. */
  const markerFade = () =>
    span(CH.differ + 0.45, CH.differ + 0.7) * (1 - span(CH.differ + 1.0, CH.differ + 1.25));

  return (
    <group ref={root} visible={false}>
      <instancedMesh
        ref={people}
        args={[PERSON, undefined, layout.total]}
        frustumCulled={false}
      >
        <meshStandardMaterial
          ref={peopleMat}
          transparent
          roughness={0.42}
          metalness={0.04}
          envMapIntensity={0.6}
        />
      </instancedMesh>

      <instancedMesh ref={boxes} args={[BOX, undefined, BOX_COUNT]} frustumCulled={false}>
        <meshStandardMaterial
          ref={boxMat}
          transparent
          roughness={0.35}
          metalness={0.08}
          envMapIntensity={0.6}
        />
      </instancedMesh>

      {/* The two alleles found at the one position the marker points to. */}
      <LetterPlate
        letter="A"
        textures={letters}
        size={0.4}
        position={[layout.markerX + 0.05, layout.markerY + 0.5, 0]}
        fade={markerFade}
      />
      <LetterPlate
        letter="G"
        textures={letters}
        size={0.4}
        position={[layout.markerX + 0.65, layout.markerY + 0.5, 0]}
        fade={markerFade}
      />

      <Anchor
        position={[layout.pickX, layout.pickY + 2.5, layout.pickZ]}
        title="one individual"
        body="one of many in this group"
        tone="accent"
        opacity={() => pulse(CH.population + 0.2, CH.population + 0.9, 0.3)}
      />

      <WorldNote
        position={n.count}
        opacity={() => pulse(CH.frequency + 0.05, CH.frequency + 0.7, 0.22)}
      >
        60 in 100 carry A
      </WorldNote>

      <WorldNote
        position={n.foot}
        align={align}
        opacity={() =>
          Math.min(
            span(CH.frequency + 0.05, CH.frequency + 0.25),
            1 - span(CH.differ + 0.0, CH.differ + 0.08),
          )
        }
      >
        <span className="text-warn">illustrative example · not measured</span>
      </WorldNote>

      <WorldNote
        position={n.aPct}
        opacity={() => pulse(CH.frequency + 0.58, CH.frequency + 1.0, 0.18)}
      >
        A 60%
      </WorldNote>

      <WorldNote
        position={n.gPct}
        opacity={() => pulse(CH.frequency + 0.58, CH.frequency + 1.0, 0.18)}
      >
        G 40%
      </WorldNote>

      <WorldNote
        position={n.hundred}
        opacity={() =>
          Math.min(
            span(CH.frequency + 0.5, CH.frequency + 0.75),
            1 - span(CH.differ + 1.0, CH.differ + 1.2),
          )
        }
      >
        100%
      </WorldNote>

      {POPS.map((p, i) => (
        <WorldNote
          key={p.label}
          position={n.pop[i]}
          align={align}
          // Each label arrives with its own population.
          opacity={() =>
            Math.min(
              span(CH.frequency + 0.9 + i * 0.22, CH.frequency + 1.1 + i * 0.28),
              1 - span(CH.differ + 1.0, CH.differ + 1.2),
            )
          }
        >
          {p.label}
        </WorldNote>
      ))}

      {/* Takes over the footnote slot from t 13.1, and keeps it marked. */}
      <WorldNote
        position={n.foot}
        align={align}
        opacity={() =>
          Math.min(
            span(CH.differ + 0.1, CH.differ + 0.28),
            1 - span(CH.differ + 1.05, CH.differ + 1.25),
          )
        }
      >
        <span className="text-warn">
          same position · different populations · illustrative
        </span>
      </WorldNote>
    </group>
  );
}
