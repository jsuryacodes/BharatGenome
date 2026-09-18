"use client";

import { useMemo, useRef } from "react";
import { useFrame, useThree } from "@react-three/fiber";
import * as THREE from "three";
import { Anchor, WorldNote } from "../label";
import { clamp, lerp, rand, type ActProps } from "../scene-kit";
import { pulse, span, within } from "../timeline";

/**
 * The closing act: reference genome → representation → India → BharatGenome.
 *
 * The one claim this act makes visually is the narrow, true one: reference
 * resources have historically not represented all human populations equally,
 * and where that coverage is thin, population-specific variation is harder to
 * interpret. It does not claim the reference is wrong, average, or unusable.
 *
 * Two rules shape every design decision below.
 *  - The reference sequence is told apart by its ROLE — centred, labelled, the
 *    thing others are described against. Never by being longer, thicker,
 *    brighter or more finished than the genomes around it. Same geometry, same
 *    material, same emissive (none); only its position and its colour role
 *    differ.
 *  - India appears strictly as data structure: many distinct clusters of points,
 *    `palette.accent` varied in value only. No outline, no flag, no numbers.
 */

/** Chapter indices this act owns. `timeline.t` is in chapter units — 15.5 is
 *  halfway through chapter 15. */
const CH = { reference: 14, representation: 15, india: 16, bharat: 17 } as const;

/** The act opens 0.4 of a chapter early, while the previous act's bars recede. */
const FROM = CH.reference - 0.4;
const TO = CH.bharat + 1;

/*
 * SCHEDULE (chapter units)
 *   13.60–14.60  many genomes drift in, settle into a stack, one becomes the
 *                reference and the others are drawn against it
 *   15.00–15.60  the field of real variation; the reference resource sweeps in
 *                and covers only part of it
 *   15.60–16.05  hold
 *   16.05–16.68  the thinly covered part reorganises into many clusters
 *   16.66–17.00  the broad closing composition and the two compared sequences
 *   17.00–18.00  held. No exit: this is the last thing on the page.
 *
 * The final beat lands ON 17.0 rather than the 17.6 the composition would
 * otherwise want, because `useJourneyScroll` clamps `timeline.t` with
 * `Math.min(CHAPTER_COUNT - 1, …)` — so t can never exceed 17 and anything
 * scheduled past it would never play. Everything from 17 on is a pure hold, so
 * the act reads identically if that clamp is ever lifted.
 */

const BOX = new THREE.BoxGeometry(1, 1, 1);
const TUBE = new THREE.CylinderGeometry(1, 1, 1, 6, 1, true);
const UP = new THREE.Vector3(0, 1, 0);

/** Comparison lines drawn from the stack to the reference. A handful, not all. */
const LINES = 6;
/** Tick positions shared by the two compared sequences in the closing image. */
const PAIR_TICKS = 10;

/** Opacity lives on the shared material of each instanced mesh. */
function setOpacity(mesh: THREE.InstancedMesh | null, value: number) {
  if (!mesh) return;
  const material = mesh.material as THREE.MeshStandardMaterial;
  if (material.opacity !== value) material.opacity = value;
}

export function RepresentationAct({ palette, detail }: ActProps) {
  const aspect = useThree((s) => s.viewport.aspect);
  const portrait = aspect < 1;

  /* Instance budgets. Same content at every tier, fewer instances. */
  const budget = useMemo(() => {
    const { tier } = detail;
    return {
      bars: tier === "high" ? 58 : tier === "mid" ? 46 : 34,
      ticksPerBar: tier === "high" ? 5 : tier === "mid" ? 4 : 3,
      /* The field stands for the breadth of variation, so it wants density. */
      field: clamp(Math.round(detail.people * 6), 360, 1440),
      clusters: tier === "high" ? 34 : tier === "mid" ? 26 : 18,
    };
  }, [detail]);

  /* Layout. On portrait the rig pulls back and width binds, so everything that
     sits side by side in landscape stacks instead, and the field narrows. */
  const L = useMemo(() => {
    const p = portrait;
    return {
      barLen: p ? 4.6 : 5.6,
      barH: 0.1,
      stackH: p ? 13 : 9.6,
      stackY: 1.6,
      cloudX: p ? 2.2 : 6,
      cloudY: p ? 8 : 5,
      cloudZ: 3,
      /* The reference leaves the stack and comes forward, below it. */
      refY: p ? -6.6 : -4,
      refZ: 2.8,
      fieldW: p ? 12 : 26,
      fieldH: p ? 18 : 12.4,
      /* The reference resource: narrower than the field in both axes. Beside the
         field in landscape, above it in portrait. */
      frameW: p ? 9 : 8.2,
      frameH: p ? 5 : 8.8,
      frameX: p ? 0 : -3,
      frameY: p ? 5.6 : 0,
      clusterW: p ? 13 : 31,
      clusterH: p ? 20 : 14.5,
      /* Closing composition: clusters move out of the centre band, which the two
         compared sequences occupy. */
      bandIn: p ? 4.4 : 3.4,
      bandOut: p ? 11.5 : 9.6,
      wideX: p ? 1.4 : 1.24,
      pairLen: p ? 13 : 14.5,
      pairH: p ? 0.4 : 0.28,
      pairGap: p ? 2.2 : 1.45,
      dot: p ? 0.2 : 0.17,
    };
  }, [portrait]);

  /* Where the reference-resource frame sweeps in from: fully off the field. */
  const sweep = useMemo(
    () => ({
      x: portrait ? L.frameX : -(L.fieldW / 2 + L.frameW),
      y: portrait ? L.fieldH / 2 + L.frameH : L.frameY,
    }),
    [portrait, L],
  );

  /* Colours. Every one derives from `palette`, cloned before any mutation. */
  const tone = useMemo(
    () => ({
      /* A genome in the stack: neutral structure. Deliberately the same weight
         of colour as the reference, so the reference does not read as better. */
      genome: palette.fg.clone().lerp(palette.bg, 0.5),
      reference: palette.global.clone(),
      indian: palette.accent.clone(),
      /* Field points before the frame arrives — nothing claimed about them yet. */
      unsorted: palette.muted.clone().lerp(palette.bg, 0.4),
      covered: palette.global.clone(),
      /* Outside the reference resource. Dimmer than the covered points, but
         not so dim that the breadth of what is under-covered stops reading —
         that breadth is the whole claim of the chapter. */
      thin: palette.accent.clone().lerp(palette.bg, 0.3),
      /* The covered part receding into background context at the very end. */
      receded: palette.global
        .clone()
        .lerp(palette.muted, 0.45)
        .lerp(palette.bg, 0.35),
    }),
    [palette],
  );

  /* Cloud and stack poses for every genome bar, plus a per-bar value jitter so
     the stack does not look printed. Deterministic, so reloads are identical. */
  const barData = useMemo(() => {
    const n = budget.bars;
    const cloud = new Float32Array(n * 3);
    const stack = new Float32Array(n * 3);
    const shade = new Float32Array(n);
    for (let i = 0; i < n; i++) {
      const j = i * 3;
      const seed = i * 7 + 1;
      cloud[j] = (rand(seed) - 0.5) * 2 * L.cloudX;
      cloud[j + 1] = (rand(seed + 1.7) - 0.5) * 2 * L.cloudY;
      cloud[j + 2] = (rand(seed + 3.1) - 0.5) * 2 * L.cloudZ;
      stack[j] = (rand(seed + 5.3) - 0.5) * 0.18;
      stack[j + 1] = L.stackY + (i / Math.max(1, n - 1) - 0.5) * L.stackH;
      stack[j + 2] = (rand(seed + 6.9) - 0.5) * 0.12;
      shade[i] = 0.84 + rand(seed + 8.3) * 0.3;
    }
    return { cloud, stack, shade };
  }, [budget.bars, L]);

  /* Each bar carries its own sparse tick pattern, which is what makes it read as
     a sequence rather than a rule. Positions differ per bar; no base letters are
     shown, because the act never claims a specific allele anywhere. */
  const tickData = useMemo(() => {
    const n = budget.bars * budget.ticksPerBar;
    const at = new Float32Array(n);
    for (let i = 0; i < n; i++) at[i] = (rand(i * 3.7 + 11) - 0.5) * 0.88;
    return { at };
  }, [budget.bars, budget.ticksPerBar]);

  /* The field, its cluster destination, and its final broad composition — all
     precomputed, so no frame ever rebuilds a layout. */
  const fieldData = useMemo(() => {
    const n = budget.field;
    const base = new Float32Array(n * 3);
    const clustered = new Float32Array(n * 3);
    const wide = new Float32Array(n * 3);
    const inside = new Uint8Array(n);
    const jitter = new Float32Array(n);

    /* Cluster centres on a jittered grid: dozens of groups that cannot collide,
       which is what "many populations, with structure between them" needs. */
    const count = budget.clusters;
    const cols = Math.max(
      1,
      Math.round(Math.sqrt((count * L.clusterW) / L.clusterH)),
    );
    const rows = Math.ceil(count / cols);
    const cellW = L.clusterW / cols;
    const cellH = L.clusterH / rows;
    const cx = new Float32Array(count);
    const cy = new Float32Array(count);
    for (let k = 0; k < count; k++) {
      const col = k % cols;
      const row = Math.floor(k / cols);
      cx[k] =
        (col + 0.5) * cellW -
        L.clusterW / 2 +
        (rand(k * 5.1 + 2) - 0.5) * cellW * 0.3;
      cy[k] =
        (row + 0.5) * cellH -
        L.clusterH / 2 +
        (rand(k * 5.1 + 4) - 0.5) * cellH * 0.3;
    }

    /* The reference resource at rest, used to decide which points it covers. */
    const rx0 = L.frameX - L.frameW / 2;
    const rx1 = L.frameX + L.frameW / 2;
    const ry0 = L.frameY - L.frameH / 2;
    const ry1 = L.frameY + L.frameH / 2;

    const gCols = Math.max(1, Math.round(Math.sqrt((n * L.fieldW) / L.fieldH)));
    const gRows = Math.ceil(n / gCols);
    let uncovered = 0;
    for (let i = 0; i < n; i++) {
      const j = i * 3;
      const col = i % gCols;
      const row = Math.floor(i / gCols);
      const x =
        ((col + 0.5) / gCols - 0.5) * L.fieldW +
        (rand(i * 2.3 + 1) - 0.5) * (L.fieldW / gCols) * 0.9;
      const y =
        ((row + 0.5) / gRows - 0.5) * L.fieldH +
        (rand(i * 2.3 + 2) - 0.5) * (L.fieldH / gRows) * 0.9;
      const z = (rand(i * 2.3 + 3) - 0.5) * 1.1;
      base[j] = x;
      base[j + 1] = y;
      base[j + 2] = z;
      jitter[i] = 0.78 + rand(i * 2.3 + 4) * 0.34;

      const covered = x >= rx0 && x <= rx1 && y >= ry0 && y <= ry1;
      inside[i] = covered ? 1 : 0;
      if (covered) {
        /* Covered points hold their place and later recede into the background. */
        clustered[j] = x;
        clustered[j + 1] = y;
        clustered[j + 2] = z;
        wide[j] = x;
        wide[j + 1] = y;
        wide[j + 2] = z - 3.6;
        continue;
      }

      /* Round robin, so every cluster gets a comparable share and the motion
         reads as a reorganisation rather than a local shuffle. */
      const k = uncovered++ % count;
      const angle = rand(i * 2.3 + 5) * Math.PI * 2;
      const radius = 0.22 + rand(i * 2.3 + 6) * 0.62;
      const offX = Math.cos(angle) * radius;
      const offY = Math.sin(angle) * radius;
      const depth = (rand(i * 2.3 + 7) - 0.5) * 0.7;
      clustered[j] = cx[k] + offX;
      clustered[j + 1] = cy[k] + offY;
      clustered[j + 2] = depth;
      /* Monotone remap of the cluster's height: the arrangement survives, the
         centre band clears. */
      const away = clamp(Math.abs(cy[k]) / (L.clusterH / 2), 0, 1);
      const side = cy[k] >= 0 ? 1 : -1;
      wide[j] = (cx[k] + offX) * L.wideX;
      wide[j + 1] = side * lerp(L.bandIn, L.bandOut, away) + offY;
      wide[j + 2] = depth;
    }
    return { base, clustered, wide, inside, jitter };
  }, [budget.field, budget.clusters, L]);

  /* Label anchors. Portrait keeps every callout left of centre, where a phone
     has room for the box to open into. */
  const at = useMemo(() => {
    const p = portrait;
    const pairX = p ? -L.pairLen * 0.3 : L.pairLen / 2 + 0.35;
    return {
      reference: [
        p ? -(L.barLen / 2 + 0.25) : L.barLen / 2 + 0.25,
        L.refY + 0.55,
        L.refZ,
      ] as const,
      referenceSide: (p ? "left" : "right") as "left" | "right",
      stackNote: [0, L.stackY + L.stackH / 2 + (p ? 1.4 : 1), 0] as const,
      fieldNote: [0, -L.fieldH / 2 - (p ? 1.8 : 1.3), 0] as const,
      thin: (p
        ? [-L.fieldW * 0.22, L.frameY - L.frameH / 2 - 2.4, 1.2]
        : [L.frameX + L.frameW / 2 + 2.6, L.fieldH * 0.26, 1.2]) as readonly [
        number,
        number,
        number,
      ],
      clusterNote: [0, -L.clusterH / 2 - (p ? 2.2 : 1.6), 0] as const,
      global: [pairX, L.pairGap / 2 + (p ? 1.1 : 0.2), 0] as const,
      indian: [
        p ? pairX : -pairX,
        -L.pairGap / 2 - (p ? 1.1 : 0.2),
        0,
      ] as const,
      indianSide: (p ? "right" : "left") as "left" | "right",
      pairNote: [0, -L.pairGap / 2 - (p ? 2.6 : 1.7), 0] as const,
    };
  }, [portrait, L]);

  const root = useRef<THREE.Group>(null);
  const barsRef = useRef<THREE.InstancedMesh>(null);
  const ticksRef = useRef<THREE.InstancedMesh>(null);
  const fieldRef = useRef<THREE.InstancedMesh>(null);
  const frameRef = useRef<THREE.InstancedMesh>(null);
  const linesRef = useRef<THREE.InstancedMesh>(null);
  const connRef = useRef<THREE.InstancedMesh>(null);

  /* Reused every frame; nothing in `useFrame` allocates. `pose` carries the
     current bar positions so the ticks can follow their bar without redoing the
     drift maths. */
  const kit = useMemo(
    () => ({
      m: new THREE.Matrix4(),
      q: new THREE.Quaternion(),
      a: new THREE.Vector3(),
      b: new THREE.Vector3(),
      d: new THREE.Vector3(),
      s: new THREE.Vector3(),
      c: new THREE.Color(),
      c2: new THREE.Color(),
    }),
    [],
  );

  /* Current bar positions, so the ticks can follow their bar without redoing
     the drift maths. Held in a ref because it is written every frame. */
  const poseRef = useRef(new Float32Array(budget.bars * 3));

  /* The field is the only mesh big enough to be worth gating: it is static
     through two long holds, and re-uploading 1400 matrices per frame for nothing
     is the single most expensive thing this act could do. */
  const gate = useRef({
    key: Number.NEGATIVE_INFINITY,
    tone,
    data: fieldData,
  });

  useFrame(() => {
    const g = root.current;
    if (!g) return;
    const on = within(FROM, TO);
    if (g.visible !== on) g.visible = on;
    if (!on) return;

    /* Beat 1 — many genomes, one reference. */
    const cloudIn = span(13.6, 14.05);
    const settleIn = span(14.05, 14.5);
    const pick = span(14.32, 14.68);
    const stackVis = pulse(13.6, 15.15, 0.45);
    const linesVis = pulse(14.56, 15.12, 0.3);
    const lineDraw = span(14.6, 14.95);

    /* Beats 2 and 3 — representation, then hold. */
    const fieldIn = span(14.95, 15.4);
    const frameIn = span(15.2, 15.62);
    const frameVis = pulse(15.2, 16.6, 0.4);

    /* Beat 4 — India. */
    const clusterIn = span(16.05, 16.68);

    /* Beats 5 and 6 — BharatGenome, then held. */
    const settleWide = span(16.66, 16.96);
    const pairVis = span(16.72, 16.94);
    const connVis = span(16.84, 16.98);

    const nBars = budget.bars;
    const stacking = stackVis > 0.002 && pairVis <= 0.002;
    const pose = poseRef.current;

    if (stacking) {
      for (let i = 0; i < nBars; i++) {
        const j = i * 3;
        let x = lerp(barData.cloud[j], barData.stack[j], settleIn);
        let y = lerp(barData.cloud[j + 1], barData.stack[j + 1], settleIn);
        let z = lerp(barData.cloud[j + 2], barData.stack[j + 2], settleIn);
        if (i === 0) {
          /* The genome that becomes the reference leaves the stack for the front
             and centre. Same length, same thickness — only its role changes. */
          x = lerp(x, 0, pick);
          y = lerp(y, L.refY, pick);
          z = lerp(z, L.refZ, pick);
        }
        pose[j] = x;
        pose[j + 1] = y;
        pose[j + 2] = z;
      }
    }

    const bars = barsRef.current;
    if (bars) {
      setOpacity(bars, Math.max(stackVis, pairVis));
      if (pairVis > 0.002) {
        /* The closing image. Instance 0 is the reference sequence returning;
           instance 1 is its Indian counterpart. Instance 1 is an ordinary
           genome back in beat 1 — the two beats never overlap and every matrix
           is rewritten each frame, so one instance covers both roles. */
        bars.count = 2;
        const len = L.pairLen * lerp(0.82, 1, pairVis);
        const h = L.pairH * pairVis;
        const d = L.pairH * 0.8;
        kit.m.makeScale(len, h, d);
        kit.m.setPosition(0, L.pairGap / 2, 0);
        bars.setMatrixAt(0, kit.m);
        bars.setColorAt(0, tone.reference);
        kit.m.makeScale(len, h, d);
        kit.m.setPosition(0, -L.pairGap / 2, 0);
        bars.setMatrixAt(1, kit.m);
        bars.setColorAt(1, tone.indian);
        bars.instanceMatrix.needsUpdate = true;
        if (bars.instanceColor) bars.instanceColor.needsUpdate = true;
      } else if (stacking) {
        bars.count = nBars;
        /* Bars thin out rather than shrink away, so the stack dissolves instead
           of collapsing to points. */
        const len = L.barLen * (0.72 + 0.28 * cloudIn);
        const h = L.barH * stackVis;
        const d = L.barH * 0.7;
        for (let i = 0; i < nBars; i++) {
          const j = i * 3;
          kit.m.makeScale(len, h, d);
          kit.m.setPosition(pose[j], pose[j + 1], pose[j + 2]);
          bars.setMatrixAt(i, kit.m);
          kit.c.copy(tone.genome).multiplyScalar(barData.shade[i]);
          if (i === 0) kit.c.lerp(tone.reference, pick);
          bars.setColorAt(i, kit.c);
        }
        bars.instanceMatrix.needsUpdate = true;
        if (bars.instanceColor) bars.instanceColor.needsUpdate = true;
      } else if (bars.count !== 0) {
        bars.count = 0;
      }
    }

    const ticks = ticksRef.current;
    if (ticks) {
      setOpacity(ticks, Math.max(stackVis, pairVis) * 0.95);
      if (pairVis > 0.002) {
        /* The same tick positions on both sequences: one shared coordinate
           system, two populations read against it. */
        ticks.count = PAIR_TICKS * 2;
        const w = L.pairH * 0.34;
        const h = L.pairH * 1.7 * pairVis;
        const d = L.pairH * 0.9;
        for (let k = 0; k < PAIR_TICKS; k++) {
          const x = tickData.at[k] * L.pairLen;
          for (let row = 0; row < 2; row++) {
            const i = k * 2 + row;
            kit.m.makeScale(w, h, d);
            kit.m.setPosition(
              x,
              (row === 0 ? 1 : -1) * (L.pairGap / 2),
              L.pairH * 0.5,
            );
            ticks.setMatrixAt(i, kit.m);
            kit.c.copy(row === 0 ? tone.reference : tone.indian);
            ticks.setColorAt(i, kit.c.multiplyScalar(0.62));
          }
        }
        ticks.instanceMatrix.needsUpdate = true;
        if (ticks.instanceColor) ticks.instanceColor.needsUpdate = true;
      } else if (stacking) {
        const per = budget.ticksPerBar;
        ticks.count = nBars * per;
        const w = L.barLen * 0.018;
        const h = L.barH * 2.1 * stackVis;
        const d = L.barH * 1.6;
        const len = L.barLen * (0.72 + 0.28 * cloudIn);
        for (let b = 0; b < nBars; b++) {
          const j = b * 3;
          kit.c.copy(tone.genome).multiplyScalar(barData.shade[b] * 0.62);
          if (b === 0) kit.c.lerp(tone.reference, pick);
          for (let k = 0; k < per; k++) {
            const i = b * per + k;
            kit.m.makeScale(w, h, d);
            kit.m.setPosition(
              pose[j] + tickData.at[i] * len,
              pose[j + 1],
              pose[j + 2] + L.barH * 0.4,
            );
            ticks.setMatrixAt(i, kit.m);
            ticks.setColorAt(i, kit.c);
          }
        }
        ticks.instanceMatrix.needsUpdate = true;
        if (ticks.instanceColor) ticks.instanceColor.needsUpdate = true;
      } else if (ticks.count !== 0) {
        ticks.count = 0;
      }
    }

    /* Thin lines from a handful of the stacked genomes to the reference: what
       makes it read as the thing the others are described against. */
    const lines = linesRef.current;
    if (lines) {
      setOpacity(lines, linesVis * 0.8);
      if (linesVis > 0.002 && stacking) {
        lines.count = LINES;
        const r = 0.012;
        for (let i = 0; i < LINES; i++) {
          const src = 1 + Math.floor(((i + 0.5) / LINES) * (nBars - 2));
          const j = src * 3;
          kit.a.set(pose[j] - L.barLen * 0.42, pose[j + 1], pose[j + 2]);
          kit.b.set(-L.barLen * 0.42, L.refY, L.refZ);
          kit.d.subVectors(kit.b, kit.a).multiplyScalar(lineDraw);
          const length = kit.d.length();
          if (length < 1e-3) {
            kit.m.makeScale(0, 0, 0);
          } else {
            kit.d.divideScalar(length);
            kit.q.setFromUnitVectors(UP, kit.d);
            kit.b.copy(kit.a).addScaledVector(kit.d, length * 0.5);
            kit.s.set(r, length, r);
            kit.m.compose(kit.b, kit.q, kit.s);
          }
          lines.setMatrixAt(i, kit.m);
        }
        lines.instanceMatrix.needsUpdate = true;
      } else if (lines.count !== 0) {
        lines.count = 0;
      }
    }

    /* The reference resource: a frame narrower than the field, sweeping in to
       cover part of it. An outline, not a fill — it selects, it does not judge. */
    const frameX = lerp(sweep.x, L.frameX, frameIn);
    const frameY = lerp(sweep.y, L.frameY, frameIn);
    const x0 = frameX - L.frameW / 2;
    const x1 = frameX + L.frameW / 2;
    const y0 = frameY - L.frameH / 2;
    const y1 = frameY + L.frameH / 2;

    const frame = frameRef.current;
    if (frame) {
      setOpacity(frame, frameVis * 0.9);
      if (frameVis > 0.002) {
        frame.count = 4;
        const th = portrait ? 0.1 : 0.085;
        const grow = 0.35 + 0.65 * frameVis;
        for (let i = 0; i < 4; i++) {
          const vertical = i > 1;
          if (vertical) {
            kit.m.makeScale(th, L.frameH * grow, th);
            kit.m.setPosition(i === 2 ? x0 : x1, frameY, 1);
          } else {
            kit.m.makeScale(L.frameW * grow, th, th);
            kit.m.setPosition(frameX, i === 0 ? y1 : y0, 1);
          }
          frame.setMatrixAt(i, kit.m);
        }
        frame.instanceMatrix.needsUpdate = true;
      } else if (frame.count !== 0) {
        frame.count = 0;
      }
    }

    const field = fieldRef.current;
    if (field) {
      setOpacity(field, fieldIn);
      if (fieldIn > 0.002) {
        const n = budget.field;
        field.count = n;
        const key =
          fieldIn + frameIn * 2 + clusterIn * 4 + settleWide * 8 + frameX * 0.01;
        const g0 = gate.current;
        const dirty =
          g0.tone !== tone ||
          g0.data !== fieldData ||
          Math.abs(key - g0.key) > 8e-4;
        if (dirty) {
          g0.tone = tone;
          g0.data = fieldData;
          g0.key = key;
          const size = L.dot;
          for (let i = 0; i < n; i++) {
            const j = i * 3;
            const bx = fieldData.base[j];
            const by = fieldData.base[j + 1];
            const bz = fieldData.base[j + 2];
            let x = lerp(bx, fieldData.clustered[j], clusterIn);
            let y = lerp(by, fieldData.clustered[j + 1], clusterIn);
            let z = lerp(bz, fieldData.clustered[j + 2], clusterIn);
            x = lerp(x, fieldData.wide[j], settleWide);
            y = lerp(y, fieldData.wide[j + 1], settleWide);
            z = lerp(z, fieldData.wide[j + 2], settleWide);

            const held = fieldData.inside[i] === 1;
            const scale =
              size *
              fieldData.jitter[i] *
              fieldIn *
              (held ? lerp(1, 0.78, settleWide) : 1);
            kit.m.makeScale(scale, scale, scale);
            kit.m.setPosition(x, y, z);
            field.setMatrixAt(i, kit.m);

            /* Coloured against the frame's CURRENT rectangle, so points change
               as the edge passes them: the sweep itself does the sorting. */
            const covered = bx >= x0 && bx <= x1 && by >= y0 && by <= y1;
            kit.c.lerpColors(
              tone.unsorted,
              covered ? tone.covered : tone.thin,
              frameIn,
            );
            if (covered) {
              if (settleWide > 0) kit.c.lerp(tone.receded, settleWide);
            } else if (clusterIn > 0) {
              /* India: the thinly covered part becomes the subject. Accent,
                 varied in value only — never by appearance, never by group. */
              kit.c2.copy(tone.indian).multiplyScalar(fieldData.jitter[i]);
              kit.c.lerp(kit.c2, clusterIn);
            }
            field.setColorAt(i, kit.c);
          }
          field.instanceMatrix.needsUpdate = true;
          if (field.instanceColor) field.instanceColor.needsUpdate = true;
        }
      } else if (field.count !== 0) {
        field.count = 0;
      }
    }

    /* Connector ticks between the two sequences, at the shared tick positions.
       They tie the two readings together; they do not assert a difference. */
    const conn = connRef.current;
    if (conn) {
      setOpacity(conn, connVis * 0.55);
      if (connVis > 0.002) {
        conn.count = PAIR_TICKS;
        const w = L.pairH * 0.14;
        const h = (L.pairGap - L.pairH) * connVis;
        for (let i = 0; i < PAIR_TICKS; i++) {
          kit.m.makeScale(w, h, w);
          kit.m.setPosition(tickData.at[i] * L.pairLen, 0, 0);
          conn.setMatrixAt(i, kit.m);
        }
        conn.instanceMatrix.needsUpdate = true;
      } else if (conn.count !== 0) {
        conn.count = 0;
      }
    }
  });

  return (
    <group ref={root} visible={false}>
      <instancedMesh
        ref={barsRef}
        args={[BOX, undefined, budget.bars]}
        frustumCulled={false}
      >
        <meshStandardMaterial
          transparent
          opacity={0}
          roughness={0.34}
          metalness={0.08}
          envMapIntensity={0.6}
        />
      </instancedMesh>

      <instancedMesh
        ref={ticksRef}
        args={[BOX, undefined, budget.bars * budget.ticksPerBar]}
        frustumCulled={false}
      >
        <meshStandardMaterial
          transparent
          opacity={0}
          roughness={0.45}
          metalness={0.05}
          envMapIntensity={0.6}
        />
      </instancedMesh>

      <instancedMesh
        ref={linesRef}
        args={[TUBE, undefined, LINES]}
        frustumCulled={false}
      >
        <meshStandardMaterial
          color={palette.muted}
          transparent
          opacity={0}
          roughness={0.5}
          metalness={0}
          envMapIntensity={0.6}
        />
      </instancedMesh>

      <instancedMesh
        ref={fieldRef}
        args={[BOX, undefined, budget.field]}
        frustumCulled={false}
      >
        <meshStandardMaterial
          transparent
          opacity={0}
          roughness={0.4}
          metalness={0.05}
          envMapIntensity={0.6}
        />
      </instancedMesh>

      <instancedMesh
        ref={frameRef}
        args={[BOX, undefined, 4]}
        frustumCulled={false}
      >
        <meshStandardMaterial
          color={palette.global}
          transparent
          opacity={0}
          roughness={0.3}
          metalness={0.1}
          envMapIntensity={0.6}
        />
      </instancedMesh>

      <instancedMesh
        ref={connRef}
        args={[BOX, undefined, PAIR_TICKS]}
        frustumCulled={false}
      >
        <meshStandardMaterial
          color={palette.muted}
          transparent
          opacity={0}
          roughness={0.5}
          metalness={0}
          envMapIntensity={0.6}
        />
      </instancedMesh>

      <WorldNote
        position={at.stackNote}
        opacity={() => pulse(13.95, 14.95, 0.3)}
      >
        many genomes → comparison → reference
      </WorldNote>

      <Anchor
        position={at.reference}
        side={at.referenceSide}
        tone="global"
        title="Reference genome"
        body="A shared standard, not an average."
        opacity={() => pulse(14.6, 15.12, 0.22)}
      />

      <WorldNote
        position={at.fieldNote}
        opacity={() => pulse(15.32, 16.15, 0.28)}
      >
        <span className="block">reference resources have not</span>
        <span className="block">represented all populations equally</span>
      </WorldNote>

      <Anchor
        position={at.thin}
        title="Thin coverage"
        body="Where coverage is thin, variation is harder to interpret."
        opacity={() => pulse(15.72, 16.38, 0.28)}
      />

      <WorldNote
        position={at.clusterNote}
        opacity={() => pulse(16.3, 16.9, 0.26)}
      >
        many populations · structure between them
      </WorldNote>

      <Anchor
        position={at.global}
        tone="global"
        title="Global reference"
        opacity={() => span(16.8, 16.98)}
      />

      <Anchor
        position={at.indian}
        side={at.indianSide}
        tone="accent"
        title="Indian evidence"
        opacity={() => span(16.82, 17)}
      />

      <WorldNote position={at.pairNote} opacity={() => span(16.9, 17)}>
        the same position, read in both
      </WorldNote>
    </group>
  );
}
