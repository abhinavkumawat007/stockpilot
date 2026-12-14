"use client";

import { useMemo, useState } from "react";
import { ForecastChart } from "@/components/charts/forecast-chart";
import { chartNumber } from "@/components/charts/format";
import { DemandCard } from "@/components/dashboard/demand-card";
import { EmptyState } from "@/components/dashboard/states";
import { Select } from "@/components/ui/input";
import { buildDemandSeries, type ReportingPeriod } from "@/lib/demand-analytics";
import { sampleCategories, sampleDemand, sampleForecast } from "./sample-demand";

const forecastWithoutBounds = {
  ...sampleForecast,
  observations: sampleForecast.observations.map(({ date, units, productId }) => ({ date, units, productId })),
};

const previews = [
  ["sales", "Sales only"], ["forecast", "Sales and forecast"], ["bounds", "Forecast with bounds"],
  ["loading", "Loading"], ["unavailable", "Unavailable"], ["error", "Error"],
] as const;

function totals(label: string, summary: ReturnType<typeof buildDemandSeries>["sales"]) {
  if (!summary.days) return null;
  return (
    <div>
      <dt>{label}</dt>
      <dd>
        {summary.total === null ? "Unavailable" : `${chartNumber(summary.total)} units`}
        <small>{summary.observed} of {summary.days} days covered</small>
      </dd>
    </div>
  );
}

export function DemandLabPanel({ period }: { period: ReportingPeriod }) {
  const [view, setView] = useState<(typeof previews)[number][0]>("sales");
  const [categoryId, setCategory] = useState("");
  const [productId, setProduct] = useState("");
  const forecast = view === "bounds" ? sampleForecast : view === "forecast" ? forecastWithoutBounds : undefined;
  const status = view === "loading" || view === "unavailable" || view === "error" ? view : "ready";
  const report = useMemo(() => buildDemandSeries({ ...sampleDemand, forecast }, {
    period, categoryId: categoryId || undefined, productId: productId || undefined,
  }), [period, categoryId, productId, forecast]);

  return (
    <DemandCard status={status} filters={
      <div className="lab-demand-filters">
        <Select label="Demand preview" value={view} onChange={(event) => {
          const option = previews.find(([key]) => key === event.target.value);
          if (option) setView(option[0]);
        }}>
          {previews.map(([key, label]) => <option key={key} value={key}>{label}</option>)}
        </Select>
        <Select label="Category" value={categoryId} disabled={status !== "ready"} onChange={(event) => {
          setCategory(event.target.value);
          setProduct("");
        }}>
          <option value="">All categories</option>
          {sampleCategories.map(({ id, name }) => <option key={id} value={id}>{name}</option>)}
        </Select>
        <Select label="Product" value={productId} disabled={status !== "ready"} onChange={(event) => setProduct(event.target.value)}>
          <option value="">All products</option>
          {sampleDemand.products.filter((product) => !categoryId || categoryId === product.categoryId)
            .map(({ id, name }) => <option key={id} value={id}>{name}</option>)}
        </Select>
      </div>
    }>
      {report.sales.total === null && report.forecast.total === null ? (
        <EmptyState title="No sample sales in this range" description="Try dates in November 2026 or another product selection." />
      ) : (
        <div className="lab-demand-content">
          <dl className="lab-demand-totals" aria-label="Sample period totals">
            {totals("Recorded sales", report.sales)}
            {totals("Illustrative forecast", report.forecast)}
          </dl>
          {view === "bounds" && !report.points.some(({ interval }) => interval) && (
            <p className="chart-summary">Select one product to see its illustrative bounds.</p>
          )}
          <ForecastChart data={report.points} valueLabel="Units"
            summary={forecast ? "Illustrative forecast generated Nov 30, 2026" : "Sample daily unit sales"}
            reporting={{ historyLabel: "Recorded sales", forecastLabel: "Illustrative forecast", forecastStart: report.forecastStart }} />
        </div>
      )}
    </DemandCard>
  );
}
