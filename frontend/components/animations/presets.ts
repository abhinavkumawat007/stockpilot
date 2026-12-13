/** Motion durations use seconds. CSS-only timings live beside the keyframes in motion.css. */
export const counterTransition = { duration: 0.55, ease: [0.22, 1, 0.36, 1] } as const;

export const indicatorSpring = {
  type: "spring",
  stiffness: 540,
  damping: 40,
  mass: 0.75,
} as const;
