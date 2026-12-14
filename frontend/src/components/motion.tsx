/**
 * Motion primitives built on Framer Motion (the "domAnimation" feature set, loaded after first paint).
 *  - MotionRoot: wraps the app once; honours the operating system's "reduce motion" setting
 *    (transforms are skipped, only opacity changes remain).
 *  - PageTransition: each workspace page fades and lifts in when the route changes.
 *  - Reveal: one block fades up (optional delay).
 *  - Stagger / StaggerItem: children enter in a short cascade (cards, lists).
 * Security: Framer Motion only writes element.style from script, which the Content Security
 * Policy (style-src 'self') allows; AnimatePresence "popLayout" mode, which injects a <style>
 * element, is deliberately not used.
 * Used by: App (shell), Auth (sign-in card), Dashboard, Jobs.
 */
import { AnimatePresence, LazyMotion, MotionConfig, m } from 'framer-motion';
import type { MotionStyle } from 'framer-motion';
import type { ReactNode } from 'react';

export const EASE_OUT = [0.22, 1, 0.36, 1] as const;
const loadFeatures = () => import('./motionFeatures').then((mod) => mod.default);

export function MotionRoot({ children }: { children: ReactNode }) {
  return (
    <LazyMotion features={loadFeatures} strict>
      <MotionConfig reducedMotion="user" transition={{ duration: 0.35, ease: EASE_OUT }}>{children}</MotionConfig>
    </LazyMotion>
  );
}

export function PageTransition({ id, children }: { id: string; children: ReactNode }) {
  return (
    <AnimatePresence mode="wait" initial={false}>
      <m.div
        key={id}
        initial={{ opacity: 0, y: 14 }}
        animate={{ opacity: 1, y: 0, transition: { duration: 0.34, ease: EASE_OUT } }}
        exit={{ opacity: 0, y: -6, transition: { duration: 0.14, ease: 'easeIn' } }}
      >
        {children}
      </m.div>
    </AnimatePresence>
  );
}

export function Reveal({ children, delay = 0, className, y = 16 }: { children: ReactNode; delay?: number; className?: string; y?: number }) {
  return (
    <m.div className={className} initial={{ opacity: 0, y }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.55, ease: EASE_OUT, delay }}>
      {children}
    </m.div>
  );
}

const cascade = { hidden: {}, show: { transition: { staggerChildren: 0.06, delayChildren: 0.05 } } };
const rise = { hidden: { opacity: 0, y: 14 }, show: { opacity: 1, y: 0, transition: { duration: 0.5, ease: EASE_OUT } } };

export function Stagger({ children, className, list = false, style }: { children: ReactNode; className?: string; list?: boolean; style?: MotionStyle }) {
  const Tag = list ? m.ul : m.div;
  return <Tag className={className} style={style} variants={cascade} initial="hidden" animate="show">{children}</Tag>;
}

export function StaggerItem({ children, className, list = false }: { children: ReactNode; className?: string; list?: boolean }) {
  const Tag = list ? m.li : m.div;
  return <Tag className={className} variants={rise}>{children}</Tag>;
}
