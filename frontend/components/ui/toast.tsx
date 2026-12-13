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

function ToastItem({ title, description, tone = "neutral", dismiss }: Notice & { dismiss: () => void }) {
  const ref = useRef<HTMLLIElement>(null);

  function onOpenChange(open: boolean) {
    if (open) return;
    // Let Radix finish the exit before admitting a queued toast. Reduced motion has no exit.
    const exits = ref.current?.getAnimations() ?? [];
    void Promise.allSettled(exits.map((animation) => animation.finished)).then(dismiss);
  }

  return (
    <Primitive.Root ref={ref} className="ui-toast" data-tone={tone} onOpenChange={onOpenChange}>
      <div>
        <Primitive.Title className="text-card-title">{title}</Primitive.Title>
        {description && <Primitive.Description className="text-nav text-secondary-foreground">{description}</Primitive.Description>}
      </div>
      <Primitive.Close asChild>
        <IconButton label="Dismiss notification"><X size={16} /></IconButton>
      </Primitive.Close>
    </Primitive.Root>
  );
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
      {items.slice(0, 3).map(({ id, ...notice }) => (
        <ToastItem key={id} {...notice} dismiss={() => setItems((current) => current.filter((item) => item.id !== id))} />
      ))}
      <Primitive.Viewport className="toast-viewport" />
    </Primitive.Provider>
  );
}
