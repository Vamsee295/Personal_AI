import { lazy, Suspense, useRef, type ReactNode } from "react";
import { motion, useMotionValue, useSpring, useTransform } from "motion/react";
import type { Risk } from "@/lib/api";
import type { Status } from "@/lib/assistant";

const AgentCore = lazy(() => import("./AgentCore"));

/** 3D agent core, lazy-loaded; a flat orb stands in while three.js downloads. */
export function Core({ status, className = "" }: { status: Status; className?: string }) {
  return (
    <Suspense fallback={<div className={`grid place-items-center ${className}`}><span className="orb scale-150" /></div>}>
      <AgentCore status={status} className={className} />
    </Suspense>
  );
}

const ease = [0.22, 1, 0.36, 1] as const;

export function PageHead({ title, sub, children }: { title: string; sub?: string; children?: ReactNode }) {
  return (
    <motion.header
      className="mb-8 flex flex-wrap items-end justify-between gap-4"
      initial={{ opacity: 0, y: 14 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.5, ease }}
    >
      <div>
        <h1 className="text-[28px] font-semibold tracking-tight sm:text-[32px]">{title}</h1>
        {sub && <p className="mt-1 text-[15px] text-mute">{sub}</p>}
      </div>
      {children}
    </motion.header>
  );
}

/** Card section that rises into view. */
export function Section({ title, aside, children, className = "" }: { title: string; aside?: ReactNode; children: ReactNode; className?: string }) {
  return (
    <motion.section
      className={`card min-w-0 p-5 ${className}`}
      initial={{ opacity: 0, y: 24, scale: 0.985 }}
      whileInView={{ opacity: 1, y: 0, scale: 1 }}
      viewport={{ once: true, amount: 0.15 }}
      transition={{ duration: 0.55, ease }}
    >
      <div className="mb-3 flex items-center justify-between gap-3">
        <h2 className="text-[15px] font-semibold">{title}</h2>
        {aside}
      </div>
      {children}
    </motion.section>
  );
}

/** Tilts in 3D toward the cursor, with a soft highlight that follows it. */
export function Tilt({ children, className = "", onClick, delay = 0, as = "div" }: {
  children: ReactNode; className?: string; onClick?: () => void; delay?: number; as?: "div" | "button";
}) {
  const ref = useRef<HTMLElement>(null);
  const px = useMotionValue(0.5);
  const py = useMotionValue(0.5);
  const rx = useSpring(useTransform(py, [0, 1], [7, -7]), { stiffness: 220, damping: 18 });
  const ry = useSpring(useTransform(px, [0, 1], [-9, 9]), { stiffness: 220, damping: 18 });
  const glare = useTransform([px, py], ([x, y]: number[]) =>
    `radial-gradient(240px circle at ${x * 100}% ${y * 100}%, color-mix(in srgb, var(--ink) 7%, transparent), transparent 70%)`);
  const hover = useSpring(0, { stiffness: 200, damping: 25 }); // highlight only while the cursor is over the card
  const Comp = as === "button" ? motion.button : motion.div;

  return (
    <div className="min-w-0" style={{ perspective: 900 }}>
      <Comp
        ref={ref as never}
        onClick={onClick}
        className={`card relative w-full overflow-hidden ${className}`}
        style={{ rotateX: rx, rotateY: ry, transformStyle: "preserve-3d" }}
        initial={{ opacity: 0, y: 18 }}
        whileInView={{ opacity: 1, y: 0 }}
        viewport={{ once: true }}
        transition={{ duration: 0.5, delay, ease }}
        whileHover={{ scale: 1.02, z: 20 }}
        whileTap={{ scale: 0.985 }}
        onPointerEnter={() => hover.set(1)}
        onPointerMove={(e) => {
          const r = ref.current!.getBoundingClientRect();
          px.set((e.clientX - r.left) / r.width);
          py.set((e.clientY - r.top) / r.height);
        }}
        onPointerLeave={() => { px.set(0.5); py.set(0.5); hover.set(0); }}
      >
        <motion.span aria-hidden className="pointer-events-none absolute inset-0" style={{ background: glare, opacity: hover }} />
        <div className="relative" style={{ transform: "translateZ(24px)" }}>{children}</div>
      </Comp>
    </div>
  );
}

export function Empty({ children }: { children: ReactNode }) {
  return <p className="rounded-lg border border-dashed border-line-strong px-4 py-6 text-center text-sm text-mute">{children}</p>;
}

const RISK: Record<Risk, { label: string; dot: string }> = {
  read: { label: "auto", dot: "bg-ok" },
  act: { label: "auto · shown", dot: "bg-warn" },
  irreversible: { label: "needs approval", dot: "bg-bad" },
};
export function RiskPill({ risk }: { risk: Risk }) {
  const r = RISK[risk];
  return <span className="pill"><span className={`dot ${r.dot}`} />{r.label}</span>;
}

export function Alert({ children }: { children: ReactNode }) {
  return <div role="alert" className="rounded-xl border border-line-strong bg-surface px-4 py-3 text-sm text-body">{children}</div>;
}
