"use client";

import { useEffect, useState } from "react";
import { Database, RefreshCw, Server } from "lucide-react";
import { checkHealth, checkReadiness } from "@/lib/api";
import { IconButton } from "@/components/ui/button";
import { Card, CardHeader } from "@/components/ui/card";
import { StatusBadge } from "@/components/ui/feedback";

type Status = "Checking…" | "Connected" | "Unavailable";

export function ServiceStatus() {
  const [api, setApi] = useState<Status>("Checking…");
  const [db, setDb] = useState<Status>("Checking…");
  const [attempt, setAttempt] = useState(0);
  const checking = api === "Checking…" || db === "Checking…";

  useEffect(() => {
    const controller = new AbortController();
    const { signal } = controller;
    async function check(request: Promise<unknown>, update: (value: Status) => void) {
      try {
        await request;
        if (!signal.aborted) update("Connected");
      } catch {
        if (!signal.aborted) update("Unavailable");
      }
    }
    void check(checkHealth(signal), setApi);
    void check(checkReadiness(signal), setDb);
    return () => controller.abort();
  }, [attempt]);

  function refresh() {
    setApi("Checking…");
    setDb("Checking…");
    setAttempt((value) => value + 1);
  }

  return (
    <Card className="connectivity">
      <CardHeader className="flex items-center justify-between">
        <h2>Service connectivity</h2>
        <IconButton label="Refresh service status" loading={checking} onClick={refresh}>
          <RefreshCw size={16} />
        </IconButton>
      </CardHeader>
      {[
        { name: "FastAPI", Icon: Server, state: api },
        { name: "PostgreSQL", Icon: Database, state: db },
      ].map(({ name, Icon, state }) => (
        <div className="service-row" key={name}>
          <Icon size={16} aria-hidden /> {name}
          <StatusBadge role="status" tone={state === "Connected" ? "success" : state === "Unavailable" ? "danger" : "neutral"}>
            {state}
          </StatusBadge>
        </div>
      ))}
      <p>
        {api === "Unavailable" ? "Check that the API is running and accessible from this site."
          : db === "Unavailable" ? "The database readiness check failed. Check PostgreSQL and the API connection settings."
          : "Checks API health and the connection to PostgreSQL on page load and refresh."}
      </p>
    </Card>
  );
}
