"use client";

import { useGSAP } from "@gsap/react";
import { gsap } from "gsap";
import { ScrollTrigger } from "gsap/ScrollTrigger";

gsap.registerPlugin(ScrollTrigger, useGSAP);

function animateWorkflow(section: HTMLElement, desktop: boolean, mobile: boolean) {
  const figure = section.querySelector(".planning-diagram");
  const steps = section.querySelectorAll("li");
  // SVG paints the bottom plane first. Pair each plane with its explanation in reading order.
  const layers = Array.from(section.querySelectorAll(".diagram-layer")).reverse();
  const links = section.querySelectorAll(".layer-connections path");
  const stages = layers.map((layer, i) => [layer, steps[i]]);
  const timeline = gsap.timeline({ defaults: { ease: "power1.inOut" } });

  stages.forEach((targets, index) => gsap.set(targets, { "--level": index === 0 ? 1 : 0 }));
  for (let i = 0; i < 2; i++) {
    timeline
      .to(stages[i], { "--level": 0, duration: .6 }, i + .2)
      .to(stages[i + 1], { "--level": 1, duration: .6 }, i + .2)
      .to(links[i], { strokeDashoffset: 0, duration: .8 }, i + .2);
  }
  if (desktop) {
    timeline
      .to(layers[0], { y: -12, duration: .8 }, .1)
      .to(layers[2], { y: 12, duration: .8 }, .1)
      .to(links[0], { attr: { d: "M304 131v112" }, duration: .8 }, .1)
      .to(links[1], { attr: { d: "M304 243v112" }, duration: .8 }, .1);
  }

  function showStage({ progress }: ScrollTrigger) {
    const stage = progress < .25 ? "1" : progress < .75 ? "2" : "3";
    if (section.dataset.stage !== stage) section.dataset.stage = stage;
  }

  const trigger = ScrollTrigger.create({
    id: "stockpilot-workflow",
    trigger: mobile ? figure : section,
    start: mobile ? "top 90%" : "top top",
    end: mobile ? "bottom 55%" : () => "+=" + Math.max(280, section.offsetHeight - innerHeight * .78),
    animation: timeline,
    scrub: true,
    onRefresh: showStage,
    onUpdate: showStage,
  });
  showStage(trigger);
  return () => { delete section.dataset.stage; };
}

function revealSections(root: HTMLElement, mobile: boolean) {
  const select = gsap.utils.selector(root);
  const reveal = (target: string | Element) => ({
    trigger: typeof target === "string" ? select(target)[0] : target, start: "top 96%", end: "top 64%", scrub: true,
  });

  gsap.timeline({ scrollTrigger: reveal(".problem-story") })
    .from(select("#problem-title"), { y: mobile ? 8 : 18, opacity: .8 })
    .from(select(".problem-story > div:last-child"), { y: 9, opacity: .9 }, .16);

  for (const number of select(":is(.story-split, .capability-layout) p.eyebrow > span")) {
    gsap.from(number, { x: -6, opacity: .8, scrollTrigger: reveal(number) });
  }
  for (const drawing of select(".capability-layout dd svg")) {
    gsap.from(drawing, { y: mobile ? 5 : 12, opacity: .75, scrollTrigger: reveal(drawing) });
  }
  gsap.from(select(".account-stripes"), {
    scaleX: .76, transformOrigin: "right", opacity: .55, scrollTrigger: reveal(".account-access"),
  });
}

export default function StoryAnimations({ scope }: { scope: HTMLDivElement }) {
  useGSAP(() => {
    const workflow = scope.querySelector<HTMLElement>("#how-it-works");
    if (!workflow) return;

    const media = gsap.matchMedia();
    media.add({
      desktop: "(width >= 1024px) and (height >= 680px)",
      mobile: "(width <= 760px)",
      motion: "(prefers-reduced-motion: no-preference)",
    }, ({ conditions }) => {
      if (!conditions?.motion) return;
      revealSections(scope, conditions.mobile);
      return animateWorkflow(workflow, conditions.desktop, conditions.mobile);
    });
    return () => media.revert();
  }, { scope });
  return null;
}
