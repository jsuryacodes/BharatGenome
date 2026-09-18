"use client";

import * as THREE from "three";
import { mergeGeometries } from "three/examples/jsm/utils/BufferGeometryUtils.js";

/**
 * An abstract human glyph: a head and a tapered body, nothing more.
 *
 * Populations in this experience are never distinguished by how the figures
 * look — only by the genomic data attached to them. The glyph is deliberately
 * featureless so that it cannot be read as a depiction of any group of people.
 *
 * One unit tall, standing on y = 0, centred on x and z, so instances can be
 * placed by their feet.
 */
export function createPersonGeometry(detail: "low" | "high" = "low"): THREE.BufferGeometry {
  const radial = detail === "high" ? 16 : 8;
  const cap = detail === "high" ? 8 : 4;

  const head = new THREE.SphereGeometry(0.15, radial, Math.max(6, cap * 2));
  head.translate(0, 0.85, 0);

  // Tapered body: a cone frustum with a rounded top, so the silhouette reads
  // as shoulders without modelling any.
  const body = new THREE.CylinderGeometry(0.17, 0.26, 0.62, radial, 1, false);
  body.translate(0, 0.34, 0);

  const shoulders = new THREE.SphereGeometry(0.17, radial, cap * 2);
  shoulders.scale(1, 0.55, 1);
  shoulders.translate(0, 0.65, 0);

  const merged = mergeGeometries([head, body, shoulders], false);
  head.dispose();
  body.dispose();
  shoulders.dispose();
  if (!merged) throw new Error("person geometry could not be merged");
  merged.computeVertexNormals();
  return merged;
}

/**
 * A grid that stays readable at any count: fills row by row, centred, with the
 * last (short) row centred too. Returns column/row for index `i`.
 */
export function gridCell(
  i: number,
  total: number,
  columns: number,
): { col: number; row: number; rows: number; rowCount: number } {
  const rows = Math.ceil(total / columns);
  const row = Math.floor(i / columns);
  const rowCount = Math.min(columns, total - row * columns);
  return { col: i - row * columns, row, rows, rowCount };
}
