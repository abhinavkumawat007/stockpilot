"use client";

import dynamic from "next/dynamic";
import { createContext, useContext, useState, type ReactNode } from "react";
import { useReducedMotion } from "@/components/animations/use-reduced-motion";
import { Button } from "@/components/ui/button";

const StoryAnimations = dynamic(() => import("./story-animations"), { ssr: false });
const MotionPreference = createContext<{ enabled: boolean; toggle: () => void } | null>(null);

export function ScrollStory({ children }: { children: ReactNode }) {
  // A cached animation chunk can mount before a parent ref is attached on Back.
  const [scope, setScope] = useState<HTMLDivElement | null>(null);
  const reduced = useReducedMotion();
  const [enabled, setEnabled] = useState(true);

  return (
    <div ref={setScope}>
      <MotionPreference.Provider value={reduced ? null : { enabled, toggle: () => setEnabled(!enabled) }}>
        {children}
      </MotionPreference.Provider>
      {scope && !reduced && enabled && <StoryAnimations scope={scope} />}
    </div>
  );
}

export function StoryMotionToggle() {
  const preference = useContext(MotionPreference);
  if (!preference) return null;

  return (
    <Button
      className="story-toggle"
      variant="ghost"
      aria-pressed={preference.enabled}
      onClick={preference.toggle}
    >
      Story motion <span aria-hidden>{preference.enabled ? "On" : "Off"}</span>
    </Button>
  );
}
