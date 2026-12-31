"use client";

import { useEffect, useState } from "react";
import { Database, RefreshCw, Server } from "lucide-react";
import { checkHealth, checkReadiness } from "@/lib/api";
import { IconButton } from "@/components/ui/button";
import { Card, CardHeader } from "@/components/ui/card";
import { StatusBadge } from "@/components/ui/feedback";

type Status = "Checking…" | "Connected" | "Unavailable";
type DatabaseStatus = "Checking…" | "Connected" | "Not verified";

export function ServiceStatus() {
  const [api, setApi] = useState<Status>("Checking…");
  const [db, setDb] = useState<DatabaseStatus>("Checking…");
  const [attempt, setAttempt] = useState(0);
  const [wakingUp, setWakingUp] = useState(false);
  const checking = api === "Checking…" || db === "Checking…";

  useEffect(() => {
    const controller = new AbortController();
    const { signal } = controller;
    const wakeTimer = window.setTimeout(() => {
      if (!signal.aborted) setWakingUp(true);
    }, 4000);
    async function check<T extends "Unavailable" | "Not verified">(
      request: Promise<unknown>, update: (value: "Connected" | T) => void, failure: T,
    ) {
      try {
        await request;
        if (!signal.aborted) update("Connected");
      } catch {
        if (!signal.aborted) update(failure);
      }
    }
    const apiCheck = check(checkHealth(signal), setApi, "Unavailable");
    const dbCheck = check(checkReadiness(signal), setDb, "Not verified");
    void Promise.allSettled([apiCheck, dbCheck]).then(() => {
      window.clearTimeout(wakeTimer);
      if (!signal.aborted) setWakingUp(false);
    });
    return () => {
      window.clearTimeout(wakeTimer);
      controller.abort();
    };
  }, [attempt]);

  function refresh() {
    setApi("Checking…");
    setDb("Checking…");
    setWakingUp(false);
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
          <StatusBadge role="status" aria-label={name}
            tone={state === "Connected" ? "success" : state === "Unavailable" ? "danger" : state === "Not verified" ? "warning" : "neutral"}>
            {state}
          </StatusBadge>
        </div>
      ))}
      <p>
        {wakingUp && checking ? "The API is waking up (free-tier cold start can take up to a minute). "
          : api === "Unavailable" ? "The FastAPI health check failed. "
          : db === "Not verified" ? "The API readiness check could not confirm PostgreSQL connectivity. "
          : "Checks API health and PostgreSQL connectivity on page load and refresh. "}
        Service checks are independent of workspace data availability.
      </p>
    </Card>
  );
}
