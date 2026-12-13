"use client";

import { useId, type CSSProperties } from "react";
import "./interactive.css";

export function Slider({ label, value, onChange, min = 0, max = 100, step = 1, unit, formatValue, showValue = true }: {
  label: string;
  value: number;
  onChange: (value: number) => void;
  min?: number;
  max?: number;
  step?: number;
  unit?: string;
  formatValue?: (value: number) => string;
  showValue?: boolean;
}) {
  const id = useId();
  const display = formatValue ? formatValue(value) : unit ? `${value} ${unit}` : String(value);
  const track: CSSProperties & { "--fill": string } = {
    "--fill": max > min ? `${(value - min) / (max - min) * 100}%` : "0%",
  };
  return (
    <div className="slider-control">
      <div>
        <label htmlFor={id}>{label}</label>
        {showValue && <span aria-hidden>{display}</span>}
      </div>
      <input id={id} type="range" min={min} max={max} step={step} value={value} style={track}
        aria-valuetext={unit || formatValue ? display : undefined}
        onChange={(event) => onChange(event.target.valueAsNumber)} />
    </div>
  );
}
