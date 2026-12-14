/**
 * Small anime.js effects that make state changes readable:
 *  - CountUp: a dashboard figure counts to its new value (eased, about 0.9 s).
 *  - VerifiedSeal: a ring and tick draw themselves when a paper is verified and ready.
 *  - useCascade: list rows (verification checks) slide in one after another.
 *  - nudge: a short bounce for an element (the drop-zone icon when files are added).
 * Every effect is skipped when the user asked the system to reduce motion, and every
 * animation is cancelled when its component unmounts.
 * Used by: Dashboard (CountUp), JobDetail (VerifiedSeal, useCascade), Upload (nudge).
 */
import { animate } from 'animejs/animation';
import { createDrawable } from 'animejs/svg';
import { stagger } from 'animejs/utils';
import { useEffect, useRef, useState } from 'react';
import type { RefObject } from 'react';

export const reducedMotion = (): boolean =>
  typeof window !== 'undefined' && !!window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;

export function CountUp({ value, duration = 900 }: { value: number; duration?: number }) {
  const [shown, setShown] = useState(() => (reducedMotion() ? value : 0));
  const from = useRef(shown);
  useEffect(() => {
    if (reducedMotion() || from.current === value) {
      from.current = value;
      setShown(value);
      return;
    }
    const state = { v: from.current };
    const anim = animate(state, {
      v: value, duration, ease: 'outExpo',
      onUpdate: () => setShown(Math.round(state.v)),
      onComplete: () => { from.current = value; setShown(value); },
    });
    return () => { from.current = Math.round(state.v); anim.cancel(); };
  }, [value, duration]);
  return <span className="count-up" aria-label={String(value)}>{shown}</span>;
}

export function VerifiedSeal({ size = 40 }: { size?: number }) {
  const ref = useRef<SVGSVGElement>(null);
  useEffect(() => {
    const el = ref.current;
    if (!el || reducedMotion()) return;
    const lines = createDrawable(el.querySelectorAll('.seal-ring, .seal-tick'));
    const draw = animate(lines, { draw: ['0 0', '0 1'], duration: 900, delay: stagger(260), ease: 'inOutQuart' });
    const pop = animate(el, { scale: [0.86, 1], opacity: [0, 1], duration: 650, ease: 'outBack(2)' });
    return () => { draw.revert(); pop.revert(); };
  }, []);
  return (
    <svg ref={ref} className="seal" width={size} height={size} viewBox="0 0 40 40" aria-hidden>
      <circle className="seal-glow" cx="20" cy="20" r="17" />
      <path className="seal-ring" d="M20 3a17 17 0 1 1 0 34a17 17 0 1 1 0-34" />
      <path className="seal-tick" d="M12.5 20.5l5 5l10-11" />
    </svg>
  );
}

export function useCascade(ref: RefObject<HTMLElement>, selector: string, key: unknown) {
  useEffect(() => {
    const root = ref.current;
    if (!root || reducedMotion()) return;
    const rows = root.querySelectorAll(selector);
    if (!rows.length) return;
    const anim = animate(rows, { opacity: [0, 1], x: [-8, 0], duration: 420, delay: stagger(28), ease: 'outCubic' });
    return () => { anim.revert(); };
  }, [ref, selector, key]);
}

export function nudge(el: Element | null) {
  if (!el || reducedMotion()) return;
  animate(el, { y: [0, -10, 0], scale: [1, 1.08, 1], duration: 620, ease: 'outElastic(1, .55)' });
}
