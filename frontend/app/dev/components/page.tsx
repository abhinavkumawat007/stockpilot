import { notFound } from "next/navigation";

export default async function ComponentPage({ searchParams }: { searchParams: Promise<{ lab?: string | string[] }> }) {
  // Keep the import itself inside the development branch so it can be eliminated at build time.
  if (process.env.NODE_ENV === "development") {
    if ((await searchParams).lab === "dashboard") {
      const { DashboardLab } = await import("./dashboard-lab");
      return <DashboardLab />;
    }
    const { Showcase } = await import("./showcase");
    return <Showcase />;
  }
  notFound();
}
