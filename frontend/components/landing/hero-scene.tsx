"use client";

import { ArrowDown, Pause, Play } from "lucide-react";
import { inView } from "motion";
import { useEffect, useRef, useState, type ReactNode } from "react";
import { IconButton } from "@/components/ui/button";

function followPointer(hero: HTMLElement, drawing: HTMLElement) {
  const media = window.matchMedia(
    "(width > 980px) and (hover: hover) and (pointer: fine) and (prefers-reduced-motion: no-preference)",
  );
  let frame = 0;

  function reset() {
    cancelAnimationFrame(frame);
    drawing.style.removeProperty("transform");
  }

  function move({ clientX, clientY, pointerType }: PointerEvent) {
    if (pointerType !== "mouse") return;
    cancelAnimationFrame(frame);
    frame = requestAnimationFrame(() => {
      const bounds = hero.getBoundingClientRect();
      const x = ((clientX - bounds.left) / bounds.width - 0.5) * 12;
      const y = ((clientY - bounds.top) / bounds.height - 0.5) * 8;
      drawing.style.transform = `translate3d(${x}px, ${y}px, 0)`;
    });
  }

  function detach() {
    hero.removeEventListener("pointermove", move);
    hero.removeEventListener("pointerleave", reset);
    reset();
  }

  function sync() {
    if (!media.matches) return detach();
    hero.addEventListener("pointermove", move);
    hero.addEventListener("pointerleave", reset);
  }

  sync();
  media.addEventListener("change", sync);
  return () => {
    media.removeEventListener("change", sync);
    detach();
  };
}

export function HeroScene({ children }: { children: ReactNode }) {
  const section = useRef<HTMLElement>(null);
  const [visible, setVisible] = useState(false);
  const [paused, setPaused] = useState(false);

  useEffect(() => {
    if (!section.current) return;
    return inView(section.current, () => {
      setVisible(true);
      return () => setVisible(false);
    });
  }, []);

  useEffect(() => {
    const hero = section.current;
    const drawing = hero?.querySelector<HTMLElement>(".parcel-drawing");
    if (visible && !paused && !navigator.maxTouchPoints && hero && drawing) {
      return followPointer(hero, drawing);
    }
  }, [visible, paused]);

  const ToggleIcon = paused ? Play : Pause;
  const label = paused ? "Resume illustration motion" : "Pause illustration motion";

  return (
    <section
      className="hero"
      aria-labelledby="hero-title"
      ref={section}
      data-offscreen={!visible || undefined}
      data-paused={paused || undefined}
    >
      <div className="landing-width">
        <div className="hero-stage">{children}</div>
        <div className="hero-baseline">
          <a href="#problem" className="eyebrow"><ArrowDown size={16} aria-hidden /> Scroll to explore</a>
          <span className="hero-scale" aria-hidden />
          <span className="eyebrow" aria-hidden="true">Fig. 01 <span>/</span> Inventory model</span>
          <IconButton className="hero-toggle" label={label} title={label} onClick={() => setPaused(!paused)}>
            <ToggleIcon size={14} aria-hidden />
          </IconButton>
        </div>
      </div>
    </section>
  );
}
