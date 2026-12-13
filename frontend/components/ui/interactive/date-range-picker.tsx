"use client";

import { useId } from "react";
import { Button } from "../button";
import { Input } from "../input";
import "./interactive.css";

export type DateRange = { start: string; end: string };
const day = 86_400_000;
const presets = [7, 14, 30, 90];

function parseDate(value: string) {
  if (!/^\d{4}-\d{2}-\d{2}$/.test(value) || value.startsWith("0000-")) return NaN;
  const date = new Date(value + "T00:00:00Z");
  return Number.isFinite(date.getTime()) && date.toISOString().slice(0, 10) === value ? date.getTime() : NaN;
}

export function validateDateRange({ start, end }: DateRange): string | undefined {
  if (!start && !end) return;
  if (!start || !end) return "Enter both a start and an end date.";
  const from = parseDate(start);
  const through = parseDate(end);
  if (!Number.isFinite(from) || !Number.isFinite(through)) return "Enter valid calendar dates.";
  if (from > through) return "End date must be on or after the start date.";
}

export function DateRangePicker({ value, onChange, today }: {
  value: DateRange;
  onChange: (value: DateRange) => void;
  /** ISO calendar date for presets. Otherwise the current UTC day is used. */
  today?: string;
}) {
  const endId = useId();
  const error = validateDateRange(value);
  function rangeFor(days: number): DateRange | undefined {
    const end = today ?? new Date().toISOString().slice(0, 10);
    const endTime = parseDate(end);
    if (!Number.isFinite(endTime)) return;
    const start = new Date(endTime - (days - 1) * day).toISOString().slice(0, 10);
    if (!Number.isFinite(parseDate(start))) return;
    return { start, end };
  }

  return (
    <fieldset className="date-range-control">
      <legend>Date range</legend>
      <p className="interactive-note">Both dates are inclusive. Presets end {today ? "on " + today : "today"} in UTC.</p>
      <div className="interactive-row">
        {presets.map((days) => {
          // Evaluate the current UTC day on click unless a stable reference date was supplied.
          const range = today ? rangeFor(days) : undefined;
          const active = range?.start === value.start && range.end === value.end;
          return (
            <Button key={days} variant={active ? "secondary" : "outline"} aria-pressed={active}
              disabled={today !== undefined && !range}
              onClick={() => {
                const next = rangeFor(days);
                if (next) onChange(next);
              }}>{days} days</Button>
          );
        })}
      </div>
      <div className="interactive-dates">
        <Input label="Start date" type="date" value={value.start} aria-invalid={error ? true : undefined}
          aria-describedby={error ? endId + "-error" : undefined}
          onChange={(event) => onChange({ ...value, start: event.target.value })} />
        <Input id={endId} label="End date" type="date" value={value.end} error={error}
          onChange={(event) => onChange({ ...value, end: event.target.value })} />
      </div>
    </fieldset>
  );
}
