import type { DemandDataset, DemandForecast, DemandProduct, ReportingPeriod } from "@/lib/demand-analytics";

export const sampleSalesPeriod = { start: "2026-11-01", end: "2026-11-30" } satisfies ReportingPeriod;
export const sampleCategories = [
  { id: "tools", name: "Tools" }, { id: "lighting", name: "Lighting" }, { id: "storage", name: "Storage" },
];
const products = [
  { id: "socket", categoryId: "tools", name: "Socket set" },
  { id: "driver", categoryId: "tools", name: "Bit driver" },
  { id: "strip", categoryId: "lighting", name: "LED workshop strip" },
] satisfies DemandProduct[];

const sales = [
  85, 102, 91, 95, 113, 142, 135, 112, 124, 127, 118, 105, 138, 157, 145,
  130, 142, 139, 159, 187, 178, 155, 164, 138, 147, 144, 171, 194, 186, 202,
];

function sampleDate(index: number, month: "11" | "12") {
  return `2026-${month}-${String(index + 1).padStart(2, "0")}`;
}

export const sampleDemand = {
  products,
  sales: {
    period: sampleSalesPeriod,
    observations: sales.flatMap((total, index) => {
      const socket = index === 4 ? 0 : Math.floor(total * .32);
      const driver = Math.floor(total * .26);
      const date = sampleDate(index, "11");
      return [
        { productId: "socket", date, unitsSold: socket },
        { productId: "driver", date, unitsSold: index === 7 ? null : driver },
        { productId: "strip", date, unitsSold: total - socket - driver },
      ];
    }),
  },
} satisfies DemandDataset;

export const sampleForecast = {
  generatedOn: "2026-11-30",
  horizon: { start: "2026-12-01", end: "2026-12-10" },
  target: "unit-sales",
  observations: [187, 192, 203, 195, 208, 217, 206, 218, 225, 214].flatMap((total, index) =>
    products.map(({ id }, productIndex) => {
      const units = Math.round(total * [.32, .26, .42][productIndex]);
      return {
        productId: id,
        date: sampleDate(index, "12"),
        units,
        bounds: index === 3 ? undefined : { lower: units - 9 - index, upper: units + 10 + index },
      };
    })),
} satisfies DemandForecast;
