"use client";

import { ArrowUpRight, LockKeyhole, Search } from "lucide-react";
import { useRouter } from "next/navigation";
import { useEffect, useId, useRef, useState, type ReactElement } from "react";
import { Dialog, DialogContent, DialogTrigger } from "../dialog";
import { Input } from "../input";
import "./interactive.css";

export type CommandDestination = { label: string; keywords?: string } &
  ({ href: `/${string}`; planned?: false } | { planned: true; href?: never });

export function CommandPalette({ destinations, trigger, shortcut = true }: {
  destinations: readonly CommandDestination[];
  trigger: ReactElement;
  shortcut?: boolean;
}) {
  const router = useRouter();
  const [open, setOpen] = useState(false);
  const [query, setQuery] = useState("");
  const [selected, setSelected] = useState<number>();
  const input = useRef<HTMLInputElement>(null);
  const previousFocus = useRef<HTMLElement | null>(null);
  const activeOption = useRef<HTMLLIElement>(null);
  const list = useId();

  function changeOpen(next: boolean) {
    if (next) {
      previousFocus.current = document.activeElement instanceof HTMLElement ? document.activeElement : null;
      setQuery("");
      setSelected(undefined);
    }
    setOpen(next);
  }

  useEffect(() => {
    if (!shortcut) return;
    function handleShortcut(event: KeyboardEvent) {
      if (event.defaultPrevented || event.repeat || event.isComposing || event.altKey || event.shiftKey ||
          !(event.metaKey || event.ctrlKey) || event.key.toLowerCase() !== "k") return;
      if (document.querySelector('[role="dialog"][data-state="open"], [role="menu"][data-state="open"]')) return;
      event.preventDefault();
      changeOpen(true);
    }
    window.addEventListener("keydown", handleShortcut);
    return () => window.removeEventListener("keydown", handleShortcut);
  }, [shortcut]);

  const matches = destinations.filter(({ label, keywords }) =>
    (label + " " + (keywords ?? "")).toLowerCase().includes(query.trim().toLowerCase()),
  );
  const enabled = matches.flatMap((item, index) => item.planned ? [] : [index]);
  const index = selected !== undefined && enabled.includes(selected) ? selected : enabled[0];

  useEffect(() => {
    if (open) activeOption.current?.scrollIntoView({ block: "nearest" });
  }, [open, index]);

  function navigate(item: CommandDestination | undefined) {
    if (!item || item.planned) return;
    setOpen(false);
    router.push(item.href);
  }

  return (
    <Dialog open={open} onOpenChange={changeOpen}>
      <DialogTrigger asChild>{trigger}</DialogTrigger>
      <DialogContent
        title="Command palette" description="Search destinations. Use the arrow keys to move and Enter to open."
        className="command-palette" onOpenAutoFocus={(event) => {
          event.preventDefault();
          input.current?.focus();
        }}
        onCloseAutoFocus={(event) => {
          if (previousFocus.current?.isConnected && previousFocus.current.getClientRects().length && previousFocus.current !== document.body) {
            event.preventDefault();
            previousFocus.current.focus({ preventScroll: true });
          }
        }}
      >
        <Input ref={input} label="Find a destination" value={query} autoComplete="off"
          role="combobox" aria-autocomplete="list" aria-haspopup="listbox" aria-expanded="true" aria-controls={list}
          aria-activedescendant={index === undefined ? undefined : `${list}-${index}`}
          icon={<Search aria-hidden size={16} />}
          onChange={(event) => { setQuery(event.target.value); setSelected(undefined); }}
          onKeyDown={(event) => {
            if (event.nativeEvent.isComposing) return;
            if (event.key === "Enter") {
              event.preventDefault();
              if (index !== undefined) navigate(matches[index]);
            } else if (["ArrowDown", "ArrowUp"].includes(event.key)) {
              event.preventDefault();
              if (!enabled.length || index === undefined) return;
              const step = event.key === "ArrowDown" ? 1 : -1;
              setSelected(enabled[(enabled.indexOf(index) + step + enabled.length) % enabled.length]);
            }
          }} />
        <ul id={list} className="command-results" role="listbox" aria-label="Destinations">
          {matches.map((item, i) => (
            <li key={item.label} id={`${list}-${i}`} role="option" aria-selected={i === index}
              aria-disabled={item.planned || undefined}
              ref={i === index ? activeOption : undefined}
              onPointerMove={() => { if (!item.planned) setSelected(i); }}
              onMouseDown={(event) => event.preventDefault()}
              onClick={() => navigate(item)}>
              <span>{item.label}</span>
              {item.planned ? <span className="command-planned"><LockKeyhole size={12} aria-hidden /> Planned</span>
                : <ArrowUpRight size={15} aria-hidden />}
            </li>
          ))}
        </ul>
        {matches.length === 0 && <p className="interactive-note" role="status">No destinations match your search.</p>}
      </DialogContent>
    </Dialog>
  );
}
