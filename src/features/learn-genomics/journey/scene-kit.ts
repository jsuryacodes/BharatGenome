"use client";

import { useEffect, useMemo, useState } from "react";
import * as THREE from "three";

/* ------------------------------------------------------------------ palette
   The scene takes its colours from the site's CSS custom properties, so the
   3D world follows the BharatGenome theme (including light/dark) instead of
   carrying a second, competing palette. */

export interface Palette {
  fg: THREE.Color;
  muted: THREE.Color;
  border: THREE.Color;
  bg: THREE.Color;
  surface: THREE.Color;
  /** Indian / variant / focus. */
  accent: THREE.Color;
  /** Global / reference. */
  global: THREE.Color;
  warn: THREE.Color;
  /** A, T, G, C — standard sequencing convention, tuned to the site palette. */
  base: Record<BaseLetter, THREE.Color>;
  dark: boolean;
}

export type BaseLetter = "A" | "T" | "G" | "C";

export const BASES: readonly BaseLetter[] = ["A", "T", "G", "C"];

export const BASE_NAME: Record<BaseLetter, string> = {
  A: "Adenine",
  T: "Thymine",
  G: "Guanine",
  C: "Cytosine",
};

export const COMPLEMENT: Record<BaseLetter, BaseLetter> = {
  A: "T",
  T: "A",
  G: "C",
  C: "G",
};

/** Purines are two fused rings; pyrimidines are one. Drives base geometry. */
export const IS_PURINE: Record<BaseLetter, boolean> = {
  A: true,
  G: true,
  T: false,
  C: false,
};

/** Hydrogen bonds holding each pair together. A–T has two, G–C has three. */
export const H_BONDS: Record<BaseLetter, number> = { A: 2, T: 2, G: 3, C: 3 };

const BASE_HEX = {
  light: { A: "#2f7d63", T: "#b4432c", G: "#a9791a", C: "#2f5d8a" },
  dark: { A: "#5fbd9b", T: "#e07a5f", G: "#d9b44a", C: "#7fb0dd" },
} as const;

function readVar(styles: CSSStyleDeclaration, name: string, fallback: string) {
  const value = styles.getPropertyValue(name).trim();
  return new THREE.Color(value || fallback);
}

/**
 * Turns an ink colour into a surface colour.
 *
 * The site's tokens are chosen to be read as text on paper, so most of them are
 * far too dark to use as albedo: lit by a key light and run through ACES, a
 * #b4531a sphere comes out near-black with a white highlight. Raising lightness
 * into a usable band — in perceptual sRGB, not the linear working space — keeps
 * the hue and the identity of every token while making it survive being a
 * material.
 */
function albedo(color: THREE.Color, floor: number, ceiling = 0.78): THREE.Color {
  const hsl = { h: 0, s: 0, l: 0 };
  color.getHSL(hsl, THREE.SRGBColorSpace);
  return color
    .clone()
    .setHSL(
      hsl.h,
      Math.min(0.62, hsl.s),
      clamp(hsl.l, floor, ceiling),
      THREE.SRGBColorSpace,
    );
}

function readPalette(): Palette {
  const styles = getComputedStyle(document.documentElement);
  const dark = window.matchMedia("(prefers-color-scheme: dark)").matches;
  // The lighter base set reads correctly as a lit surface in either theme, so
  // it is used for both; the theme only shifts how far everything is lifted.
  const hex = BASE_HEX.dark;
  const floor = dark ? 0.56 : 0.5;
  return {
    fg: albedo(readVar(styles, "--fg", "#16130f"), dark ? 0.72 : 0.34, 0.86),
    muted: albedo(readVar(styles, "--muted", "#6b6558"), 0.52),
    border: albedo(readVar(styles, "--border", "#e6e2da"), 0.62, 0.88),
    // Background and surface are lights and fog, not albedo: they stay exact.
    bg: readVar(styles, "--bg", "#fbfaf8"),
    surface: readVar(styles, "--surface", "#ffffff"),
    accent: albedo(readVar(styles, "--accent", "#b4531a"), floor + 0.04),
    global: albedo(readVar(styles, "--global", "#2f5d8a"), floor + 0.04),
    warn: albedo(readVar(styles, "--warn", "#8a6d1f"), floor + 0.06),
    base: {
      A: albedo(new THREE.Color(hex.A), floor),
      T: albedo(new THREE.Color(hex.T), floor),
      G: albedo(new THREE.Color(hex.G), floor),
      C: albedo(new THREE.Color(hex.C), floor),
    },
    dark,
  };
}

const FALLBACK_PALETTE: Palette = {
  fg: new THREE.Color("#16130f"),
  muted: new THREE.Color("#6b6558"),
  border: new THREE.Color("#e6e2da"),
  bg: new THREE.Color("#fbfaf8"),
  surface: new THREE.Color("#ffffff"),
  accent: new THREE.Color("#b4531a"),
  global: new THREE.Color("#2f5d8a"),
  warn: new THREE.Color("#8a6d1f"),
  base: {
    A: new THREE.Color(BASE_HEX.light.A),
    T: new THREE.Color(BASE_HEX.light.T),
    G: new THREE.Color(BASE_HEX.light.G),
    C: new THREE.Color(BASE_HEX.light.C),
  },
  dark: false,
};

export function usePalette(): Palette {
  // Read during the first render rather than in an effect: the scene is
  // client-only, so there is no server pass to disagree with and no frame spent
  // showing fallback colours.
  const [palette, setPalette] = useState<Palette>(() =>
    typeof document === "undefined" ? FALLBACK_PALETTE : readPalette(),
  );
  useEffect(() => {
    const mq = window.matchMedia("(prefers-color-scheme: dark)");
    const sync = () => setPalette(readPalette());
    mq.addEventListener("change", sync);
    return () => mq.removeEventListener("change", sync);
  }, []);
  return palette;
}

/* -------------------------------------------------------------- device tier
   Geometry budgets, not feature switches: every chapter renders the same
   content at every tier, just with fewer segments and fewer instances. */

export type Tier = "low" | "mid" | "high";

export interface Detail {
  tier: Tier;
  /** Backbone segments drawn per base pair in the long helix. */
  helixSegments: number;
  /** Radial segments on backbone tubes and base rings. */
  round: number;
  /** Individuals in the population field. */
  people: number;
  /** Floating particles in the ambient field. */
  motes: number;
  /** Chromatin coil segments. */
  coil: number;
  /** Max device pixel ratio. */
  dpr: [number, number];
}

const DETAIL: Record<Tier, Omit<Detail, "tier">> = {
  low: { helixSegments: 2, round: 8, people: 100, motes: 0, coil: 120, dpr: [1, 1.5] },
  mid: { helixSegments: 3, round: 12, people: 160, motes: 140, coil: 200, dpr: [1, 1.75] },
  high: { helixSegments: 4, round: 18, people: 240, motes: 260, coil: 300, dpr: [1, 2] },
};

function detectTier(): Tier {
  if (typeof navigator === "undefined") return "mid";
  const cores = navigator.hardwareConcurrency ?? 4;
  const coarse = window.matchMedia("(pointer: coarse)").matches;
  const narrow = window.innerWidth < 820;
  if (coarse && narrow) return cores >= 8 ? "mid" : "low";
  if (cores <= 4) return "mid";
  return "high";
}

export function useDetail(): Detail {
  const [tier] = useState<Tier>(detectTier);
  return useMemo(() => ({ tier, ...DETAIL[tier] }), [tier]);
}

/** Drops one tier when the frame rate cannot keep up (wired to drei's monitor). */
export function downgrade(tier: Tier): Tier {
  return tier === "high" ? "mid" : "low";
}

export function detailFor(tier: Tier): Detail {
  return { tier, ...DETAIL[tier] };
}

/* --------------------------------------------------------------- helix maths
   B-form DNA, right-handed, ~10 base pairs per turn. The two backbones are
   offset by 150° rather than 180°, which is what produces the wide major
   groove and narrow minor groove you can see on the finished helix. */

export const HELIX = {
  radius: 0.82,
  /** Vertical rise per base pair. */
  rise: 0.27,
  bpPerTurn: 10,
  /** Angular offset of the second backbone, in radians. */
  strandOffset: (150 * Math.PI) / 180,
  /** How far the base ring sits from the axis. */
  baseInset: 0.3,
} as const;

/** Angle of backbone `strand` at base-pair index `i`. */
export function helixAngle(i: number, strand: 0 | 1): number {
  return (
    (i * Math.PI * 2) / HELIX.bpPerTurn + (strand === 1 ? HELIX.strandOffset : 0)
  );
}

/** Backbone point for base pair `i` on `strand`, written into `out`. */
export function helixPoint(
  i: number,
  strand: 0 | 1,
  out: THREE.Vector3,
  radius = HELIX.radius,
  rise = HELIX.rise,
): THREE.Vector3 {
  const a = helixAngle(i, strand);
  return out.set(Math.sin(a) * radius, i * rise, Math.cos(a) * radius);
}

/* ------------------------------------------------------------------ helpers */

export const lerp = THREE.MathUtils.lerp;
export const clamp = THREE.MathUtils.clamp;

/** Frame-rate independent approach toward a target. */
export function damp(current: number, target: number, lambda: number, dt: number) {
  return THREE.MathUtils.damp(current, target, lambda, dt);
}

export function smoothstep(edge0: number, edge1: number, x: number) {
  const t = clamp((x - edge0) / (edge1 - edge0), 0, 1);
  return t * t * (3 - 2 * t);
}

/** Deterministic pseudo-random in 0..1, so layouts are stable across reloads. */
export function rand(seed: number): number {
  const x = Math.sin(seed * 127.1 + 311.7) * 43758.5453;
  return x - Math.floor(x);
}

/* --------------------------------------------------------- base letter atlas
   Letters drawn into a canvas texture rather than fetched as a 3D font: the
   glyphs match the page's typeface, cost one small texture, and never depend
   on a network request at runtime. */

/** The page's resolved font stack, so canvas glyphs match the site typography. */
function siteFontStack(): string {
  const family = getComputedStyle(document.body).fontFamily;
  return family || "ui-sans-serif, system-ui, sans-serif";
}

export function makeLetterTexture(
  letter: string,
  color: string,
  font = "ui-sans-serif, system-ui, sans-serif",
): THREE.CanvasTexture {
  const size = 128;
  const canvas = document.createElement("canvas");
  canvas.width = size;
  canvas.height = size;
  const ctx = canvas.getContext("2d");
  if (ctx) {
    ctx.clearRect(0, 0, size, size);
    ctx.fillStyle = color;
    ctx.font = `700 ${Math.round(size * 0.66)}px ${font}`;
    ctx.textAlign = "center";
    ctx.textBaseline = "middle";
    ctx.fillText(letter, size / 2, size * 0.54);
  }
  const texture = new THREE.CanvasTexture(canvas);
  texture.colorSpace = THREE.SRGBColorSpace;
  texture.anisotropy = 4;
  return texture;
}

export type LetterTextures = Record<BaseLetter, THREE.CanvasTexture>;

/** One texture per base letter, rebuilt on theme change and disposed with it. */
export function useLetterTextures(palette: Palette): LetterTextures | null {
  const [textures, setTextures] = useState<LetterTextures | null>(null);

  useEffect(() => {
    let cancelled = false;
    const build = () => {
      if (cancelled) return;
      const font = siteFontStack();
      const made = Object.fromEntries(
        BASES.map((b) => [
          b,
          makeLetterTexture(b, `#${palette.base[b].getHexString()}`, font),
        ]),
      ) as LetterTextures;
      setTextures(made);
    };
    // Always wait on the font set, even when it has already settled: the
    // promise is already resolved in that case, and going through it keeps the
    // state update out of the effect's synchronous path.
    void document.fonts.ready.then(build);
    return () => {
      cancelled = true;
    };
  }, [palette]);

  useEffect(
    () => () => {
      if (textures) BASES.forEach((b) => textures[b].dispose());
    },
    [textures],
  );

  return textures;
}

/* --------------------------------------------------------------- act contract
   Every act is a self-contained chapter range of the one persistent scene. It
   receives the resolved theme and the device budget, switches its own group off
   when it is off stage (`within()` from ./timeline), and animates from
   `timeline.t` inside `useFrame` without ever setting React state. */

export interface ActProps {
  palette: Palette;
  detail: Detail;
  letters: LetterTextures | null;
}

/**
 * Scale factor that keeps a wide composition inside a narrow viewport.
 *
 * The camera rig already backs off on portrait, which buys vertical room but
 * costs horizontal room — so wide arrangements still need to shrink. `wideness`
 * is the aspect ratio at which the composition is designed to sit at 1.0.
 */
export function fitScale(aspect: number, wideness = 1.3, min = 0.52): number {
  return clamp(aspect / wideness, min, 1);
}

/**
 * Poses a cylinder (unit height, +Y axis) so it spans from `a` to `b`.
 *
 * `holder` must be a throwaway Object3D, never the InstancedMesh being written
 * to: posing the mesh itself would move every instance with it.
 */
export function orientStick(
  holder: THREE.Object3D,
  a: THREE.Vector3,
  b: THREE.Vector3,
  radius: number,
  scratch: THREE.Vector3,
): THREE.Matrix4 {
  scratch.subVectors(b, a);
  const length = scratch.length() || 0.0001;
  holder.position.copy(a).addScaledVector(scratch, 0.5);
  holder.quaternion.setFromUnitVectors(STICK_UP, scratch.divideScalar(length));
  holder.scale.set(radius, length, radius);
  holder.updateMatrix();
  return holder.matrix;
}

const STICK_UP = new THREE.Vector3(0, 1, 0);

/*
 * A note for anyone adding an InstancedMesh here: do NOT set `vertexColors` on
 * its material. Per-instance colour comes from `setColorAt`, which three.js
 * wires up through `instanceColor` on its own. `vertexColors` additionally asks
 * the shader for a per-vertex `color` attribute, and on geometry that has none
 * the attribute reads as black and multiplies the whole mesh to black.
 */
