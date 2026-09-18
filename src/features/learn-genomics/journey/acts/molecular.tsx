"use client";

import { useMemo, useRef } from "react";
import { useFrame, useThree } from "@react-three/fiber";
import * as THREE from "three";
import { Anchor, LetterPlate, WorldNote } from "../label";
import {
  BASE_MODELS,
  BallStick,
  PHOSPHATE,
  SUGAR,
  type MoleculeModel,
} from "../molecule";
import {
  BASE_NAME,
  H_BONDS,
  fitScale,
  orientStick,
  type ActProps,
  type BaseLetter,
  type Palette,
} from "../scene-kit";
import { span, timeline, within } from "../timeline";

/**
 * Act I — the building block, and the four bases.
 *
 * Chapter 0 (`nucleotide`) builds one nucleotide, pulls it apart into its three
 * parts so each can be named, puts it back together, and then chains three of
 * them so "millions joined end to end" is something the student has seen once.
 *
 * Chapter 1 (`bases`) keeps the adenine from that nucleotide and brings in the
 * other three, grouped purines above pyrimidines — a grouping that is doing
 * real work, because the two-ring / one-ring difference is why a purine always
 * pairs with a pyrimidine. The two pairs then form, with the correct number of
 * hydrogen bonds each, and stack.
 *
 * Geometry is ball-and-stick from the real ring topologies (see molecule.tsx);
 * bond lengths are regularised for legibility, so this is a faithful teaching
 * model rather than a molecularly exact one.
 */

const CH = { nucleotide: 0, bases: 1 };
const FROM = -0.2;
const TO = CH.bases + 1.15;

/* Where each part of the nucleotide sits, and the direction it travels when the
   model is pulled apart to be labelled. Positions were chosen so the two
   linking bonds come out at the same length as the ring bonds. */
const PART = {
  phosphate: {
    position: new THREE.Vector3(-1.42, 0.52, 0),
    away: new THREE.Vector3(-0.78, 0.56, 0.1).normalize(),
  },
  sugar: {
    position: new THREE.Vector3(-0.58, -0.02, 0),
    rotation: new THREE.Euler(0, -0.5, 0.12),
    away: new THREE.Vector3(-0.12, -0.84, 0.26).normalize(),
  },
  base: {
    position: new THREE.Vector3(0.06, -0.2, 0.06),
    rotation: new THREE.Euler(0.25, 0.15, -0.06),
    away: new THREE.Vector3(0.86, 0.36, -0.12).normalize(),
  },
} as const;

/** The two bonds that join the three parts, as fixed world endpoints. */
const LINKS = [
  {
    a: new THREE.Vector3(-1.06, 0.16, -0.36), // a phosphate oxygen
    b: new THREE.Vector3(-0.886, 0.443, -0.144), // C5′ of the sugar
    from: PART.phosphate.away,
    to: PART.sugar.away,
  },
  {
    a: new THREE.Vector3(-0.365, -0.284, 0.117), // C1′ of the sugar
    b: new THREE.Vector3(0.06, -0.2, 0.06), // N9 of the base
    from: PART.sugar.away,
    to: PART.base.away,
  },
] as const;

/** Offset to the next nucleotide along the chain: 3′ of one sugar to the next
 *  phosphate, which is the bond the sugar-phosphate backbone is made of. */
const CHAIN_STEP = new THREE.Vector3(0.7735, -0.7668, 0.4747);

const MAX_SEPARATION = 0.34;

/* The 2×2 arrangement of the four bases: purines on top, pyrimidines below,
   because that shape difference is the reason the pairing works the way it
   does. Pairing partners sit in the same column. */
const BASE_SLOT: Record<BaseLetter, THREE.Vector3> = {
  A: new THREE.Vector3(-1.62, 0.72, 0),
  G: new THREE.Vector3(0.62, 0.72, 0),
  T: new THREE.Vector3(-1.62, -0.78, 0),
  C: new THREE.Vector3(0.62, -0.78, 0),
};

/** Adenine is already on screen, carried over from the nucleotide, so it
 *  cross-fades into its slot a beat before the other three arrive. */
const baseEntry = (letter: BaseLetter) =>
  letter === "A"
    ? span(CH.bases - 0.06, CH.bases + 0.16)
    : span(CH.bases + 0.02, CH.bases + 0.26);
const baseExit = () => span(CH.bases + 0.92, CH.bases + 1.12);
const basePresence = (letter: BaseLetter) => baseEntry(letter) * (1 - baseExit());

/** Anchor-to-anchor width of a formed base pair, in base-model units. */
const PAIR_SPAN = 2.3;

/* Where the two finished pairs sit once they have formed. A–T above G–C, both
   centred, so the stack reads as the beginning of a ladder. */
const PAIR_ROW: Record<"AT" | "GC", { y: number; z: number }> = {
  AT: { y: 0.46, z: 0 },
  GC: { y: -0.5, z: 0 },
};

const STICK = new THREE.CylinderGeometry(1, 1, 1, 8, 1, true);
const HBOND_DOT = new THREE.SphereGeometry(1, 8, 6);

export function MolecularAct({ palette, detail, letters }: ActProps) {
  const root = useRef<THREE.Group>(null);
  const aspect = useThree((s) => s.viewport.aspect);
  const fit = fitScale(aspect, 1.45, 0.46);

  return (
    <group ref={root} scale={fit}>
      <Nucleotides palette={palette} letters={letters} rootRef={root} />
      <Bases palette={palette} letters={letters} detail={detail} />
    </group>
  );
}

/* --------------------------------------------------------------- nucleotides */

function Nucleotides({
  palette,
  letters,
  rootRef,
}: {
  palette: Palette;
  letters: ActProps["letters"];
  rootRef: React.RefObject<THREE.Group | null>;
}) {
  const spin = useRef<THREE.Group>(null);

  // The act owns the root's visibility flag, so it lives with the first group
  // that is on stage.
  useFrame(({ clock }) => {
    const g = rootRef.current;
    if (g) {
      const on = within(FROM, TO);
      if (g.visible !== on) g.visible = on;
      if (!on) return;
    }
    if (!spin.current) return;
    // A slow oscillation rather than a spin: the model never turns away from
    // the orientation its labels were placed for.
    spin.current.rotation.y = timeline.reduced
      ? 0
      : Math.sin(clock.elapsedTime * 0.32) * 0.2;
  });

  /** 1 while the nucleotide chapter owns the stage, easing out into chapter 1. */
  const present = () => 1 - span(CH.bases + 0.02, CH.bases + 0.3);
  /** How far the three parts are pulled apart, 0..1. */
  const opened = () =>
    span(0.19, 0.33) * (1 - span(0.55, 0.72));
  /** The two neighbouring nucleotides that make the chain. */
  const chained = () => span(0.78, 0.99) * (1 - span(CH.bases + 0.0, CH.bases + 0.16));

  const colors = useMemo(
    () => ({
      // Gold phosphate, neutral sugar, the base in its own colour: three reads
      // in one glance, and it keeps `accent` free for "the thing in focus",
      // which it means everywhere else in the journey.
      phosphate: palette.warn.clone(),
      sugar: palette.muted.clone().lerp(palette.fg, 0.35),
    }),
    [palette],
  );

  return (
    <group ref={spin} position={[0.15, 0.02, 0]}>
      <NucleotideModel
        palette={palette}
        colors={colors}
        letters={letters}
        separation={opened}
        fade={present}
        labelled
      />
      {[1, -1].map((direction) => (
        <group
          key={direction}
          position={CHAIN_STEP.clone().multiplyScalar(direction)}
        >
          <NucleotideModel
            palette={palette}
            colors={colors}
            letters={letters}
            separation={() => 0}
            fade={() => chained() * 0.82}
          />
        </group>
      ))}

      <Anchor
        position={[-1.9, 1.0, 0.2]}
        title="Phosphate"
        body="Links one nucleotide to the next."
        tone="warn"
        side="left"
        opacity={() => span(0.21, 0.32) * (1 - span(0.74, 0.86))}
      />
      <Anchor
        position={[-0.7, -0.95, 0.3]}
        title="Sugar"
        body="Deoxyribose — the ring the rest hangs off."
        side="left"
        opacity={() => span(0.3, 0.41) * (1 - span(0.74, 0.86))}
      />
      <Anchor
        position={[1.35, 0.25, 0]}
        title="Nitrogenous base"
        body="The part that carries the information."
        tone="accent"
        opacity={() => span(0.4, 0.51) * (1 - span(0.74, 0.86))}
      />
      <WorldNote
        position={[0.1, -1.35, 0]}
        opacity={() => span(0.58, 0.7) * (1 - span(0.76, 0.86))}
      >
        one nucleotide
      </WorldNote>
      <Anchor
        position={[1.0, -1.5, 0.4]}
        title="A strand"
        body="Millions of these, joined end to end."
        opacity={() => span(0.84, 0.95) * (1 - span(CH.bases, CH.bases + 0.12))}
      />
    </group>
  );
}

/** One nucleotide: three parts that can be pulled apart, plus their two bonds. */
function NucleotideModel({
  palette,
  colors,
  letters,
  separation,
  fade,
  labelled = false,
}: {
  palette: Palette;
  colors: { phosphate: THREE.Color; sugar: THREE.Color };
  letters: ActProps["letters"];
  separation: () => number;
  fade: () => number;
  labelled?: boolean;
}) {
  const phosphate = useRef<THREE.Group>(null);
  const sugar = useRef<THREE.Group>(null);
  const base = useRef<THREE.Group>(null);
  const sticks = useRef<THREE.Mesh[]>([]);

  const scratch = useMemo(
    () => ({
      a: new THREE.Vector3(),
      b: new THREE.Vector3(),
      dir: new THREE.Vector3(),
    }),
    [],
  );

  useFrame(() => {
    const open = separation() * MAX_SEPARATION;
    if (phosphate.current)
      phosphate.current.position
        .copy(PART.phosphate.position)
        .addScaledVector(PART.phosphate.away, open);
    if (sugar.current)
      sugar.current.position
        .copy(PART.sugar.position)
        .addScaledVector(PART.sugar.away, open);
    if (base.current)
      base.current.position
        .copy(PART.base.position)
        .addScaledVector(PART.base.away, open);

    LINKS.forEach((link, i) => {
      const mesh = sticks.current[i];
      if (!mesh) return;
      scratch.a.copy(link.a).addScaledVector(link.from, open);
      scratch.b.copy(link.b).addScaledVector(link.to, open);
      orientStick(mesh, scratch.a, scratch.b, 0.03, scratch.dir);
      const material = mesh.material as THREE.Material;
      material.opacity = fade() * (1 - separation() * 0.45);
      mesh.visible = material.opacity > 0.02;
    });
  });

  return (
    <group>
      <group ref={phosphate} position={PART.phosphate.position}>
        <BallStick
          model={PHOSPHATE}
          color={colors.phosphate}
          palette={palette}
          fade={fade}
        />
      </group>
      <group
        ref={sugar}
        position={PART.sugar.position}
        rotation={PART.sugar.rotation}
      >
        <BallStick
          model={SUGAR}
          color={colors.sugar}
          palette={palette}
          fade={fade}
        />
      </group>
      <group
        ref={base}
        position={PART.base.position}
        rotation={PART.base.rotation}
      >
        <BallStick
          model={BASE_MODELS.A}
          color={palette.base.A}
          palette={palette}
          fade={fade}
        />
        {labelled && letters && (
          <LetterPlate
            letter="A"
            textures={letters}
            size={0.3}
            position={[0.72, 0.02, 0.24]}
            fade={fade}
          />
        )}
      </group>
      {LINKS.map((_, i) => (
        <mesh
          key={i}
          geometry={STICK}
          ref={(mesh) => {
            if (mesh) sticks.current[i] = mesh;
          }}
        >
          <meshStandardMaterial
            color={colors.sugar}
            roughness={0.45}
            transparent
            opacity={0}
          />
        </mesh>
      ))}
    </group>
  );
}

/* ---------------------------------------------------------------- four bases */

/** Which way a base faces, and where it sits, at each stage of chapter 1. */
interface BaseStage {
  /** Position of the base's sugar-attachment atom. */
  at: THREE.Vector3;
  /** Rotation about Y: 0 points the base along +X, π mirrors it. */
  turn: number;
}

function Bases({
  palette,
  letters,
  detail,
}: {
  palette: Palette;
  letters: ActProps["letters"];
  detail: ActProps["detail"];
}) {
  const groups = useRef<Record<BaseLetter, THREE.Group | null>>({
    A: null,
    T: null,
    G: null,
    C: null,
  });

  /** The layout each base is in once the pairs have formed. */
  const paired = useMemo<Record<BaseLetter, BaseStage>>(() => {
    const half = PAIR_SPAN / 2;
    return {
      A: { at: new THREE.Vector3(-half, PAIR_ROW.AT.y, PAIR_ROW.AT.z), turn: 0 },
      T: { at: new THREE.Vector3(half, PAIR_ROW.AT.y, PAIR_ROW.AT.z), turn: Math.PI },
      G: { at: new THREE.Vector3(-half, PAIR_ROW.GC.y, PAIR_ROW.GC.z), turn: 0 },
      C: { at: new THREE.Vector3(half, PAIR_ROW.GC.y, PAIR_ROW.GC.z), turn: Math.PI },
    };
  }, []);

  const scratch = useMemo(() => new THREE.Vector3(), []);

  /** Bases arrive, pair up, then the pairs stack and tilt into a short ladder. */
  const pairing = () => span(CH.bases + 0.3, CH.bases + 0.52);
  const stacking = () => span(CH.bases + 0.74, CH.bases + 0.97);

  useFrame(() => {
    const pair = pairing();
    const stack = stacking();

    (Object.keys(groups.current) as BaseLetter[]).forEach((letter) => {
      const group = groups.current[letter];
      if (!group) return;
      const slot = BASE_SLOT[letter];
      const target = paired[letter];
      // Grid slot → pairing position, then the whole stack draws together.
      scratch.lerpVectors(slot, target.at, pair);
      const squeeze = 1 - stack * 0.28;
      group.position.set(
        scratch.x * squeeze,
        scratch.y * (1 - stack * 0.34),
        scratch.z,
      );
      group.rotation.y = target.turn * pair;
      const presence = basePresence(letter);
      const scale = presence * (0.72 + 0.13 * presence);
      group.scale.setScalar(Math.max(0.0001, scale));
      group.visible = scale > 0.01;
    });
  });

  return (
    <group>
      {(Object.keys(BASE_SLOT) as BaseLetter[]).map((letter) => (
        <group
          key={letter}
          ref={(group) => {
            groups.current[letter] = group;
          }}
        >
          <group rotation={[0, 0, 0]}>
            <BallStick
              model={BASE_MODELS[letter] as MoleculeModel}
              color={palette.base[letter]}
              palette={palette}
              fade={() => basePresence(letter)}
            />
          </group>
        </group>
      ))}

      <BaseLetters letters={letters} groups={groups} />
      <HydrogenBonds palette={palette} detail={detail} />

      {(["A", "G", "T", "C"] as BaseLetter[]).map((letter, i) => (
        <Anchor
          key={letter}
          position={[
            BASE_SLOT[letter].x + (i % 2 === 0 ? -0.15 : 0.62),
            BASE_SLOT[letter].y + 0.5,
            0.1,
          ]}
          title={`${BASE_NAME[letter]} (${letter})`}
          side={i % 2 === 0 ? "left" : "right"}
          opacity={() =>
            span(CH.bases + 0.08 + i * 0.03, CH.bases + 0.22 + i * 0.03) *
            (1 - span(CH.bases + 0.28, CH.bases + 0.38))
          }
        />
      ))}

      <WorldNote
        position={[0, 1.62, 0]}
        opacity={() =>
          span(CH.bases + 0.12, CH.bases + 0.26) *
          (1 - span(CH.bases + 0.3, CH.bases + 0.4))
        }
      >
        two rings · purines
      </WorldNote>
      <WorldNote
        position={[0, -1.46, 0]}
        opacity={() =>
          span(CH.bases + 0.14, CH.bases + 0.28) *
          (1 - span(CH.bases + 0.3, CH.bases + 0.4))
        }
      >
        one ring · pyrimidines
      </WorldNote>

      <Anchor
        position={[0.1, 0.95, 0.35]}
        title="A pairs with T"
        body={`${H_BONDS.A} hydrogen bonds`}
        tone="accent"
        opacity={() =>
          span(CH.bases + 0.5, CH.bases + 0.62) * (1 - span(CH.bases + 0.8, CH.bases + 0.9))
        }
      />
      <Anchor
        position={[0.1, -1.05, 0.35]}
        title="G pairs with C"
        body={`${H_BONDS.G} hydrogen bonds`}
        tone="global"
        opacity={() =>
          span(CH.bases + 0.56, CH.bases + 0.68) * (1 - span(CH.bases + 0.8, CH.bases + 0.9))
        }
      />
      <WorldNote
        position={[0, 1.35, 0]}
        opacity={() =>
          span(CH.bases + 0.82, CH.bases + 0.94) * (1 - span(CH.bases + 1.0, CH.bases + 1.1))
        }
      >
        base pairs, stacking into a strand
      </WorldNote>
    </group>
  );
}

/** The A/T/G/C glyphs, kept out of the base groups so they never mirror. */
function BaseLetters({
  letters,
  groups,
}: {
  letters: ActProps["letters"];
  groups: React.RefObject<Record<BaseLetter, THREE.Group | null>>;
}) {
  const plates = useRef<Record<BaseLetter, THREE.Group | null>>({
    A: null,
    T: null,
    G: null,
    C: null,
  });

  useFrame(() => {
    (Object.keys(plates.current) as BaseLetter[]).forEach((letter) => {
      const plate = plates.current[letter];
      const source = groups.current?.[letter];
      if (!plate || !source) return;
      // Ride the base, but keep facing the camera side and never mirror.
      const reach = 0.62 * source.scale.x;
      const mirrored = Math.cos(source.rotation.y) < 0 ? -1 : 1;
      plate.position.set(
        source.position.x + reach * mirrored,
        source.position.y + 0.02,
        source.position.z + 0.3,
      );
      plate.visible = source.visible;
      plate.scale.setScalar(source.scale.x);
    });
  });

  if (!letters) return null;

  return (
    <group>
      {(["A", "T", "G", "C"] as BaseLetter[]).map((letter) => (
        <group
          key={letter}
          ref={(group) => {
            plates.current[letter] = group;
          }}
        >
          <LetterPlate
            letter={letter}
            textures={letters}
            size={0.34}
            fade={() => basePresence(letter)}
          />
        </group>
      ))}
    </group>
  );
}

/** The hydrogen bonds in each pair — two for A–T, three for G–C. */
function HydrogenBonds({
  palette,
  detail,
}: {
  palette: Palette;
  detail: ActProps["detail"];
}) {
  const mesh = useRef<THREE.InstancedMesh>(null);
  const dots = 3;
  const total = (H_BONDS.A + H_BONDS.G) * dots;

  const scratch = useMemo(
    () => ({ matrix: new THREE.Matrix4(), position: new THREE.Vector3() }),
    [],
  );

  useFrame(() => {
    const instanced = mesh.current;
    if (!instanced) return;
    const formed = span(CH.bases + 0.42, CH.bases + 0.6);
    const gone = span(CH.bases + 0.92, CH.bases + 1.06);
    const strength = formed * (1 - gone);
    const material = instanced.material as THREE.Material;
    material.opacity = strength * 0.85;
    instanced.visible = strength > 0.02;
    if (!instanced.visible) return;

    const squeeze = 1 - span(CH.bases + 0.74, CH.bases + 0.97) * 0.28;
    let i = 0;
    ([
      ["A", PAIR_ROW.AT.y, H_BONDS.A],
      ["G", PAIR_ROW.GC.y, H_BONDS.G],
    ] as const).forEach(([, rowY, bonds]) => {
      const y = rowY * (1 - span(CH.bases + 0.74, CH.bases + 0.97) * 0.34);
      for (let b = 0; b < bonds; b++) {
        // Bonds are spread across the pairing edge, which is why three fit
        // between G and C and only two between A and T.
        const offset = (b - (bonds - 1) / 2) * 0.17;
        for (let d = 0; d < dots; d++) {
          const x = (d - (dots - 1) / 2) * 0.12 * squeeze;
          scratch.position.set(x, y + offset, 0);
          scratch.matrix.makeScale(0.028, 0.028, 0.028);
          scratch.matrix.setPosition(scratch.position);
          instanced.setMatrixAt(i++, scratch.matrix);
        }
      }
    });
    instanced.count = i;
    instanced.instanceMatrix.needsUpdate = true;
  });

  return (
    <instancedMesh
      ref={mesh}
      args={[HBOND_DOT, undefined, total]}
      frustumCulled={false}
    >
      <meshStandardMaterial
        color={palette.muted}
        roughness={0.5}
        transparent
        opacity={0}
        envMapIntensity={detail.tier === "low" ? 0.3 : 0.6}
      />
    </instancedMesh>
  );
}
