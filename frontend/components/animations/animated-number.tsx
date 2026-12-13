"use client";

import type { AnimationPlaybackControls } from "motion";
import { useEffectEvent, useLayoutEffect, useMemo, useRef } from "react";
import { counterTransition } from "./presets";
import { useReducedMotion } from "./use-reduced-motion";

type AnimatedNumberProps = {
  value: number;
  locale?: string;
  format?: Intl.NumberFormatOptions;
  /** Duration in seconds. Set to zero for instant changes. */
  duration?: number;
  className?: string;
};

export function AnimatedNumber({
  value, locale = "en-US", format, duration = counterTransition.duration, className = "",
}: AnimatedNumberProps) {
  const reduced = useReducedMotion();
  const current = useRef(value);
  const display = useRef<HTMLSpanElement>(null);
  const formatter = useMemo(() => new Intl.NumberFormat(locale, format), [locale, format]);
  const label = Number.isFinite(value) ? formatter.format(value) : "—";
  // Match the final precision, including the implicit scaling of percent formats.
  const fraction = formatter.formatToParts(value).find((part) => part.type === "fraction");
  const precision = (fraction?.value.length ?? 0) + (format?.style === "percent" ? 2 : 0);

  // Read the latest format without restarting a running counter for a new options object.
  const draw = useEffectEvent((frame: number) => {
    current.current = frame;
    const element = display.current;
    if (!element) return;
    const text = Object.is(frame, value) ? label : formatter.format(Number(frame.toFixed(Math.min(precision, 100))));
    if (element.textContent !== text) element.textContent = text;
  });

  useLayoutEffect(() => {
    const from = current.current;
    if (reduced || !Number.isFinite(from) || !Number.isFinite(value) || from === value ||
        !Number.isFinite(duration) || duration <= 0) {
      draw(value);
      return;
    }

    draw(from);
    let stopped = false;
    let animation: AnimationPlaybackControls | undefined;
    // Static cards and initial renders never request the animation engine.
    import("motion").then(({ animate }) => {
      if (stopped) return;
      animation = animate(from, value, {
        ...counterTransition, duration,
        onUpdate: (frame) => draw(frame),
        onComplete: () => draw(value),
      });
    }).catch(() => {
      if (!stopped) draw(value);
    });
    return () => {
      stopped = true;
      animation?.stop();
    };
  }, [value, duration, reduced]);

  return (
    <span className={`animated-number inline-grid whitespace-nowrap text-end tabular-nums ${className}`}>
      {/* The final label reserves space and is the only value exposed to assistive technology. */}
      <span className="[grid-area:1/1] select-none opacity-0">{label}</span>
      <span className="[grid-area:1/1] w-0 min-w-full" ref={display} aria-hidden>{label}</span>
    </span>
  );
}
