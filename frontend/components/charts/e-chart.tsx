"use client";

import { useEffect, useEffectEvent, useRef, useState } from "react";
import type { EChartsType } from "echarts/core";
import { chartTheme, readChartTheme, type ChartTheme } from "./theme";
import type { ChartOption } from "./types";
import "./charts.css";

export function EChart({ options, size = "regular", lineOnly = false }: {
  options: (theme: ChartTheme, compact: boolean) => ChartOption;
  size?: "regular" | "sparkline";
  /** A line plot with its own accessible HTML tooltip. */
  lineOnly?: boolean;
}) {
  const host = useRef<HTMLDivElement>(null);
  const chart = useRef<EChartsType | null>(null);
  const [failed, setFailed] = useState(false);

  const draw = useEffectEvent((animate = false) => {
    const element = host.current;
    const instance = chart.current;
    if (!element || !instance) return;
    const theme = readChartTheme(element);
    const { tooltip, ...base } = chartTheme(theme);
    const config = options(theme, instance.getWidth() < 420);
    instance.setOption({
      ...base,
      ...config,
      ...(!lineOnly && { tooltip: { ...tooltip, ...config.tooltip } }),
      animation: !lineOnly && animate && !window.matchMedia("(prefers-reduced-motion: reduce)").matches,
      animationDuration: 220,
    }, { notMerge: !lineOnly });
  });

  useEffect(() => {
    const element = host.current;
    if (!element) return;
    let cancelled = false;
    let frame = 0;
    let initialize: typeof import("./engine").init | undefined;
    let compact: boolean;
    let width = 0;
    let height = 0;

    function resize() {
      if (!element || !initialize) return;
      const nextWidth = element.clientWidth;
      const nextHeight = element.clientHeight;
      if (!nextWidth || !nextHeight || (nextWidth === width && nextHeight === height)) return;
      width = nextWidth;
      height = nextHeight;
      if (!chart.current) {
        chart.current = initialize(element, undefined, { renderer: "svg" });
        compact = chart.current.getWidth() < 420;
        draw(true);
      } else {
        chart.current.resize({ animation: { duration: 0 } });
        const nextCompact = chart.current.getWidth() < 420;
        if (compact !== nextCompact) {
          compact = nextCompact;
          draw();
        }
      }
    }

    const sizes = new ResizeObserver(() => {
      cancelAnimationFrame(frame);
      frame = requestAnimationFrame(resize);
    });
    const palette = new MutationObserver(() => draw());
    const motion = window.matchMedia("(prefers-reduced-motion: reduce)");
    const updateMotion = () => draw();
    sizes.observe(element);
    palette.observe(document.documentElement, { attributes: true, attributeFilter: ["class"] });
    motion.addEventListener("change", updateMotion);

    const engine = lineOnly ? import("./line-engine") : import("./engine");
    engine.then(({ init }) => {
      if (cancelled) return;
      initialize = init;
      resize();
    }).catch(() => {
      if (!cancelled) setFailed(true);
    });

    return () => {
      cancelled = true;
      sizes.disconnect();
      palette.disconnect();
      motion.removeEventListener("change", updateMotion);
      cancelAnimationFrame(frame);
      chart.current?.dispose();
      chart.current = null;
    };
  }, [lineOnly]);

  useEffect(() => { draw(); }, [options]);

  return (
    <>
      <div className="echart-plot" data-size={size} ref={host} aria-hidden="true" hidden={failed} />
      {failed && <p className="chart-summary" role="status">Chart unavailable. The data table is still available.</p>}
    </>
  );
}
