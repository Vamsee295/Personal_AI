/**
 * AgentCore – Ultron's 3D "presence": a particle sphere with an inner lattice, orbit rings and a dot floor.
 * Monochrome (follows the theme's --ink), energy follows the agent's status, tilts toward the cursor.
 * Loaded lazily so three.js never blocks first paint.
 */
import { useEffect, useMemo, useRef, useState } from "react";
import { Canvas, useFrame } from "@react-three/fiber";
import * as THREE from "three";
import type { Status } from "@/lib/assistant";

const ENERGY: Record<Status, number> = { idle: 0.25, listening: 0.7, working: 1, waiting: 0.6, offline: 0.06 };

/** A CSS custom property that re-reads when the theme changes. */
function useCssVar(name: string, fallback: string) {
  const read = () => getComputedStyle(document.documentElement).getPropertyValue(name).trim() || fallback;
  const [value, setValue] = useState(read);
  useEffect(() => {
    const update = () => setValue(read());
    const mo = new MutationObserver(update);
    mo.observe(document.documentElement, { attributes: true, attributeFilter: ["data-theme"] });
    const mq = matchMedia("(prefers-color-scheme: dark)");
    mq.addEventListener("change", update);
    return () => { mo.disconnect(); mq.removeEventListener("change", update); };
  }, []); // eslint-disable-line react-hooks/exhaustive-deps
  return value;
}

const reducedMotion = () => matchMedia("(prefers-reduced-motion: reduce)").matches;

// Fibonacci sphere: evenly spread points.
function spherePoints(n: number, r: number) {
  const pos = new Float32Array(n * 3);
  const seed = new Float32Array(n);
  const golden = Math.PI * (3 - Math.sqrt(5));
  for (let i = 0; i < n; i++) {
    const y = 1 - (i / (n - 1)) * 2;
    const rad = Math.sqrt(1 - y * y);
    const th = golden * i;
    pos.set([Math.cos(th) * rad * r, y * r, Math.sin(th) * rad * r], i * 3);
    seed[i] = Math.random();
  }
  return { pos, seed };
}

const vertex = /* glsl */ `
  uniform float uTime; uniform float uEnergy; uniform float uSize;
  attribute float aSeed;
  varying float vAlpha;
  void main() {
    vec3 p = position;
    float wave = sin(p.y * 3.0 + uTime * (0.8 + uEnergy * 2.2) + aSeed * 6.283) * 0.5 + 0.5;
    float swell = 1.0 + wave * (0.04 + uEnergy * 0.14);
    p *= swell;
    vec4 mv = modelViewMatrix * vec4(p, 1.0);
    gl_PointSize = uSize * (0.6 + wave * 0.9) * (6.0 / -mv.z);
    gl_Position = projectionMatrix * mv;
    vAlpha = 0.25 + wave * 0.75;
  }`;

const fragment = /* glsl */ `
  uniform vec3 uColor; varying float vAlpha;
  void main() {
    float d = length(gl_PointCoord - 0.5);
    if (d > 0.5) discard;
    gl_FragColor = vec4(uColor, vAlpha * smoothstep(0.5, 0.15, d));
  }`;

function Core({ status, ink }: { status: Status; ink: string }) {
  const group = useRef<THREE.Group>(null!);
  const lattice = useRef<THREE.Mesh>(null!);
  const rings = useRef<THREE.Group>(null!);
  const energy = useRef(ENERGY[status]);
  const still = useMemo(reducedMotion, []);
  const { pos, seed } = useMemo(() => spherePoints(2600, 1.55), []);
  const color = useMemo(() => new THREE.Color(ink), [ink]);
  const uniforms = useMemo(
    () => ({ uTime: { value: 0 }, uEnergy: { value: energy.current }, uSize: { value: 2.4 }, uColor: { value: color } }),
    [], // eslint-disable-line react-hooks/exhaustive-deps
  );
  useEffect(() => { uniforms.uColor.value = color; }, [color, uniforms]);

  useFrame((state, dt) => {
    const target = ENERGY[status];
    energy.current += (target - energy.current) * Math.min(1, dt * 2.5);
    const e = energy.current;
    uniforms.uEnergy.value = e;
    if (still) return;
    uniforms.uTime.value += dt;
    const spin = dt * (0.12 + e * 0.5);
    group.current.rotation.y += spin;
    // lean toward the cursor
    group.current.rotation.x += (state.pointer.y * 0.35 - group.current.rotation.x) * dt * 2;
    group.current.rotation.z += (-state.pointer.x * 0.2 - group.current.rotation.z) * dt * 2;
    lattice.current.rotation.x -= spin * 1.4;
    lattice.current.rotation.y -= spin * 0.8;
    const pulse = status === "waiting" ? 1 + Math.sin(state.clock.elapsedTime * 4) * 0.06 : 1 + e * 0.05;
    lattice.current.scale.setScalar(pulse);
    rings.current.rotation.z += spin * 1.6;
  });

  return (
    <group ref={group}>
      <points>
        <bufferGeometry>
          <bufferAttribute attach="attributes-position" args={[pos, 3]} />
          <bufferAttribute attach="attributes-aSeed" args={[seed, 1]} />
        </bufferGeometry>
        <shaderMaterial vertexShader={vertex} fragmentShader={fragment} uniforms={uniforms} transparent depthWrite={false} />
      </points>
      <mesh ref={lattice}>
        <icosahedronGeometry args={[0.85, 1]} />
        <meshBasicMaterial color={color} wireframe transparent opacity={0.35} />
      </mesh>
      <mesh scale={0.22}>
        <sphereGeometry args={[1, 32, 32]} />
        <meshBasicMaterial color={color} />
      </mesh>
      <group ref={rings}>
        {[0, 1].map((i) => (
          <mesh key={i} rotation={[Math.PI / 2 + (i ? 0.5 : -0.35), i ? 0.4 : -0.2, 0]}>
            <torusGeometry args={[2.05 + i * 0.22, 0.004, 8, 160]} />
            <meshBasicMaterial color={color} transparent opacity={0.45 - i * 0.15} />
          </mesh>
        ))}
      </group>
    </group>
  );
}

/** Perspective dot floor: gives the scene depth without visual noise. */
function Floor({ ink }: { ink: string }) {
  const pos = useMemo(() => {
    const pts: number[] = [];
    for (let x = -14; x <= 14; x++) for (let z = -14; z <= 6; z++) pts.push(x * 0.45, 0, z * 0.45);
    return new Float32Array(pts);
  }, []);
  return (
    <points position={[0, -2.35, 0]}>
      <bufferGeometry><bufferAttribute attach="attributes-position" args={[pos, 3]} /></bufferGeometry>
      <pointsMaterial color={ink} size={0.035} transparent opacity={0.35} sizeAttenuation />
    </points>
  );
}

export default function AgentCore({ status, className = "" }: { status: Status; className?: string }) {
  const ink = useCssVar("--ink", "#0a0a0a");
  const bg = useCssVar("--bg", "#ffffff");
  return (
    <div className={className} aria-hidden>
      <Canvas
        dpr={[1, 2]}
        camera={{ position: [0, 0.6, 6.2], fov: 42 }}
        gl={{ antialias: true, alpha: true, powerPreference: "low-power" }}
        frameloop={reducedMotion() ? "demand" : "always"}
      >
        <fog attach="fog" args={[bg, 6, 11]} key={bg} />
        <Core status={status} ink={ink} />
        <Floor ink={ink} />
      </Canvas>
    </div>
  );
}
