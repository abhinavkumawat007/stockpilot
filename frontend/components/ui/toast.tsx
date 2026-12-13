"use client";

import * as Primitive from "@radix-ui/react-toast";
import { X } from "lucide-react";
import { createContext, useCallback, useContext, useRef, useState, type ReactNode } from "react";
import { IconButton } from "./button";
import type { Tone } from "./feedback";

type Notice = { title: string; description?: string; tone?: Tone };
const ToastContext = createContext<((notice: Notice) => void) | null>(null);

export function useToast() {
  const notify = useContext(ToastContext);
  if (!notify) throw new Error("useToast requires a ToastProvider");
  return notify;
}

export function ToastProvider({ children }: { children: ReactNode }) {
  const [items, setItems] = useState<(Notice & { id: number })[]>([]);
  const sequence = useRef(0);
  const notify = useCallback((notice: Notice) => {
    const item = { ...notice, id: ++sequence.current };
    setItems((current) => [...current, item]);
  }, []);

  return (
    <Primitive.Provider duration={6000}>
      <ToastContext.Provider value={notify}>{children}</ToastContext.Provider>
      {items.slice(0, 3).map(({ id, title, description, tone = "neutral" }) => (
        <Primitive.Root
          key={id}
          className="ui-toast"
          data-tone={tone}
          onOpenChange={(open) => {
            if (!open) setItems((current) => current.filter((item) => item.id !== id));
          }}
        >
          <div>
            <Primitive.Title className="text-card-title">{title}</Primitive.Title>
            {description && <Primitive.Description className="text-nav text-secondary-foreground">{description}</Primitive.Description>}
          </div>
          <Primitive.Close asChild>
            <IconButton label="Dismiss notification"><X size={16} /></IconButton>
          </Primitive.Close>
        </Primitive.Root>
      ))}
      <Primitive.Viewport className="toast-viewport" />
    </Primitive.Provider>
  );
}
