import { notFound } from "next/navigation";

export default async function ComponentPage() {
  // Keep the import itself inside the development branch so it can be eliminated at build time.
  if (process.env.NODE_ENV === "development") {
    const { Showcase } = await import("./showcase");
    return <Showcase />;
  }
  notFound();
}
