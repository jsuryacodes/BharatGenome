"use client";

import { useMemo, useRef } from "react";
import { useFrame, useThree } from "@react-three/fiber";
import * as THREE from "three";
import { CHAPTERS, OUTRO_POSE, type CameraPose } from "./chapters";
import { clamp } from "./scene-kit";
import { timeline } from "./timeline";

const POSES: CameraPose[] = [...CHAPTERS.map((c) => c.camera), OUTRO_POSE];

/**
 * Drives the camera from the scroll timeline.
 *
 * Each chapter's pose is the pose at its *start*, so the rig is always easing
 * from the current chapter toward the next one: the camera never comes to a
 * dead stop, which is what makes the journey read as one continuous flight
 * rather than a series of static shots.
 *
 * Portrait viewports get pulled back and widened, because a composition framed
 * for a 16:9 window crops badly on a phone.
 */
export function CameraRig() {
  const aspect = useThree((s) => s.viewport.aspect);

  const vectors = useMemo(
    () => ({
      pos: POSES.map((p) => new THREE.Vector3(...p.pos)),
      target: POSES.map((p) => new THREE.Vector3(...p.target)),
    }),
    [],
  );

  const poseRef = useRef({
    pos: new THREE.Vector3(...POSES[0].pos),
    target: new THREE.Vector3(...POSES[0].target),
    fov: POSES[0].fov,
  });
  const scratchRef = useRef({
    pos: new THREE.Vector3(),
    target: new THREE.Vector3(),
  });

  useFrame(({ camera, pointer }, delta) => {
    const last = POSES.length - 1;
    const t = clamp(timeline.t, 0, last);
    const i = Math.min(last - 1, Math.floor(t));
    const f = t - i;
    // Ease inside each segment so the camera settles at every chapter.
    const e = f * f * (3 - 2 * f);

    const scratch = scratchRef.current;
    scratch.pos.lerpVectors(vectors.pos[i], vectors.pos[i + 1], e);
    scratch.target.lerpVectors(vectors.target[i], vectors.target[i + 1], e);
    let fov = THREE.MathUtils.lerp(POSES[i].fov, POSES[i + 1].fov, e);

    // Portrait compensation. Deliberately gentle: the acts reflow their own
    // layouts for portrait and the wide ones scale themselves down, so a large
    // pull-back here would shrink everything twice over.
    if (aspect < 1) {
      const pull = THREE.MathUtils.lerp(1, 1.18, clamp((1 - aspect) / 0.55, 0, 1));
      scratch.pos.sub(scratch.target).multiplyScalar(pull).add(scratch.target);
      fov = Math.min(62, fov + (1 - aspect) * 9);
    }

    // Leave room for the chapter panel: on a wide screen it sits in the left
    // column, so the subject is panned to the right of centre; on portrait it
    // sits along the bottom, so the subject is panned up. Panning the camera and
    // its target together keeps the framing honest — nothing is skewed.
    const distance = scratch.pos.distanceTo(scratch.target);
    const halfHeight = distance * Math.tan((fov * Math.PI) / 360);
    if (aspect > 1.15) {
      const shift = halfHeight * aspect * 0.33;
      scratch.pos.x -= shift;
      scratch.target.x -= shift;
    } else {
      const shift = halfHeight * 0.28;
      scratch.pos.y -= shift;
      scratch.target.y -= shift;
    }

    // A whisper of pointer parallax. Enough to feel alive, not enough to notice.
    if (!timeline.reduced) {
      scratch.pos.x += pointer.x * 0.22;
      scratch.pos.y += pointer.y * 0.16;
    }

    const lambda = timeline.reduced ? 12 : 4.5;
    const step = Math.min(delta, 1 / 20);
    poseRef.current.pos.x = THREE.MathUtils.damp(poseRef.current.pos.x, scratch.pos.x, lambda, step);
    poseRef.current.pos.y = THREE.MathUtils.damp(poseRef.current.pos.y, scratch.pos.y, lambda, step);
    poseRef.current.pos.z = THREE.MathUtils.damp(poseRef.current.pos.z, scratch.pos.z, lambda, step);
    poseRef.current.target.x = THREE.MathUtils.damp(poseRef.current.target.x, scratch.target.x, lambda, step);
    poseRef.current.target.y = THREE.MathUtils.damp(poseRef.current.target.y, scratch.target.y, lambda, step);
    poseRef.current.target.z = THREE.MathUtils.damp(poseRef.current.target.z, scratch.target.z, lambda, step);
    poseRef.current.fov = THREE.MathUtils.damp(poseRef.current.fov, fov, lambda, step);

    const lens = camera as THREE.PerspectiveCamera;
    lens.position.copy(poseRef.current.pos);
    lens.lookAt(poseRef.current.target);
    if (Math.abs(lens.fov - poseRef.current.fov) > 0.01) {
      lens.fov = poseRef.current.fov;
      lens.updateProjectionMatrix();
    }
  });

  return null;
}
