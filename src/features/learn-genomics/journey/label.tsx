"use client";

import { useRef, type ReactNode } from "react";
import { Html } from "@react-three/drei";
import { useFrame } from "@react-three/fiber";
import * as THREE from "three";
import type { LetterTextures, BaseLetter } from "./scene-kit";

export type Tone = "neutral" | "accent" | "global" | "warn";

const TONE_CLASS: Record<Tone, string> = {
  neutral: "border-border",
  accent: "border-accent/45",
  global: "border-global/45",
  warn: "border-warn/45",
};

const DOT_CLASS: Record<Tone, string> = {
  neutral: "bg-muted",
  accent: "bg-accent",
  global: "bg-global",
  warn: "bg-warn",
};

/**
 * A callout pinned to a point in the 3D world.
 *
 * Opacity is a function evaluated per frame and written straight to the DOM
 * node, so a label can fade with the scroll timeline without re-rendering
 * React. Labels are the only place the 3D scene uses DOM, which keeps the
 * typography identical to the rest of the site.
 */
export function Anchor({
  position,
  title,
  body,
  tone = "neutral",
  opacity,
  side = "right",
}: {
  position: readonly [number, number, number];
  title: string;
  body?: string;
  tone?: Tone;
  /** Evaluated every frame. Return 0 to hide. */
  opacity: () => number;
  side?: "left" | "right";
}) {
  const box = useRef<HTMLDivElement>(null);
  const shown = useRef(-1);

  useFrame(() => {
    const el = box.current;
    if (!el) return;
    const next = Math.max(0, Math.min(1, opacity()));
    if (Math.abs(next - shown.current) < 0.004) return;
    shown.current = next;
    el.style.opacity = `${next}`;
    el.style.transform = `translateY(${(1 - next) * 8}px)`;
    el.style.visibility = next < 0.01 ? "hidden" : "visible";
  });

  return (
    <Html
      position={position as unknown as THREE.Vector3}
      center={false}
      zIndexRange={[12, 4]}
      style={{ pointerEvents: "none" }}
      calculatePosition={(el, camera, size) => {
        const v = new THREE.Vector3();
        el.getWorldPosition(v).project(camera);
        return [
          (v.x * 0.5 + 0.5) * size.width,
          (-v.y * 0.5 + 0.5) * size.height,
        ];
      }}
    >
      <div
        ref={box}
        style={{ opacity: 0, visibility: "hidden" }}
        className={`pointer-events-none absolute top-0 ${
          side === "right" ? "left-0" : "right-0"
        } w-max transition-none`}
      >
        <div
          className={`flex ${side === "right" ? "flex-row" : "flex-row-reverse"} items-center gap-1.5`}
        >
          <span className={`h-1.5 w-1.5 shrink-0 rounded-full ${DOT_CLASS[tone]}`} />
          <span className={`h-px w-5 shrink-0 ${DOT_CLASS[tone]} opacity-45`} />
          <span
            className={`max-w-[min(15rem,42vw)] rounded-lg border bg-surface/92 px-2.5 py-1.5 shadow-sm backdrop-blur-sm ${TONE_CLASS[tone]}`}
          >
            <span className="block text-[10px] font-semibold uppercase tracking-[0.13em] text-fg">
              {title}
            </span>
            {/* The supporting clause is dropped on a phone: there is no room
                for it beside the object, and the chapter panel already says it. */}
            {body && (
              <span className="mt-0.5 hidden text-[11px] leading-snug text-muted sm:block">
                {body}
              </span>
            )}
          </span>
        </div>
      </div>
    </Html>
  );
}

/** Free-floating caption in the world, for figure titles and units. */
export function WorldNote({
  position,
  children,
  opacity,
  align = "center",
}: {
  position: readonly [number, number, number];
  children: ReactNode;
  opacity: () => number;
  align?: "center" | "left";
}) {
  const box = useRef<HTMLDivElement>(null);
  const shown = useRef(-1);

  useFrame(() => {
    const el = box.current;
    if (!el) return;
    const next = Math.max(0, Math.min(1, opacity()));
    if (Math.abs(next - shown.current) < 0.004) return;
    shown.current = next;
    el.style.opacity = `${next}`;
    el.style.visibility = next < 0.01 ? "hidden" : "visible";
  });

  return (
    <Html
      position={position as unknown as THREE.Vector3}
      center={align === "center"}
      zIndexRange={[11, 3]}
      style={{ pointerEvents: "none" }}
    >
      <div
        ref={box}
        style={{ opacity: 0, visibility: "hidden" }}
        className="pointer-events-none w-max text-[11px] font-medium leading-snug tracking-wide text-muted"
      >
        {children}
      </div>
    </Html>
  );
}

/* ------------------------------------------------------------ 3D base letters
   A canvas-drawn glyph on a plane. Used where a letter belongs to an object in
   the world (a base on a rung, a position in a sequence) rather than to the
   page. */

const PLANE = new THREE.PlaneGeometry(1, 1);

export function LetterPlate({
  letter,
  textures,
  size = 0.34,
  billboard = false,
  opacity = 1,
  fade,
  ...props
}: {
  letter: BaseLetter;
  textures: LetterTextures | null;
  size?: number;
  billboard?: boolean;
  opacity?: number;
  /** Per-frame opacity, so a glyph can fade as the strand turns away. */
  fade?: () => number;
} & Omit<React.ComponentProps<"mesh">, "geometry" | "material">) {
  const mesh = useRef<THREE.Mesh>(null);

  useFrame(({ camera }) => {
    const node = mesh.current;
    if (!node) return;
    if (billboard) node.quaternion.copy(camera.quaternion);
    if (fade) {
      const next = Math.max(0, Math.min(1, fade())) * opacity;
      (node.material as THREE.Material).opacity = next;
      node.visible = next > 0.01;
    }
  });

  if (!textures) return null;

  return (
    <mesh ref={mesh} geometry={PLANE} scale={size} {...props}>
      <meshBasicMaterial
        map={textures[letter]}
        transparent
        opacity={fade ? 0 : opacity}
        depthWrite={false}
        toneMapped={false}
        side={THREE.DoubleSide}
      />
    </mesh>
  );
}
