"use client";

import * as Menu from "@radix-ui/react-dropdown-menu";
import { useRef, useState, type ReactElement, type ReactNode } from "react";
import "./interactive.css";

export type DropdownEntry = { id: string } & (
  { separator: true } |
  { separator?: false; label: string; icon?: ReactNode; disabled?: boolean; destructive?: boolean; onSelect: () => void }
);

export function DropdownMenu({ trigger, items, openOnClick = false }: {
  trigger: ReactElement; items: readonly DropdownEntry[]; openOnClick?: boolean;
}) {
  const keyboard = useRef(false);
  const button = useRef<HTMLButtonElement>(null);
  const [open, setOpen] = useState(false);
  return (
    <Menu.Root modal={false} open={openOnClick ? open : undefined} onOpenChange={openOnClick ? setOpen : undefined}>
      <Menu.Trigger asChild ref={button} onPointerDown={(event) => {
        keyboard.current = false;
        if (openOnClick && event.button === 0 && !event.ctrlKey) event.preventDefault();
      }} onClick={openOnClick ? (event) => {
        if (!event.ctrlKey) setOpen((previous) => !previous);
      } : undefined} onKeyDown={(event) => {
        if (["ArrowDown", "Enter", " "].includes(event.key)) keyboard.current = true;
      }}>{trigger}</Menu.Trigger>
      <Menu.Portal>
        <Menu.Content className="interactive-menu" align="end" sideOffset={6} collisionPadding={8}
          onInteractOutside={(event) => {
            if (openOnClick && event.target instanceof Node && button.current?.contains(event.target)) event.preventDefault();
          }}
          onFocus={(event) => {
            if (!keyboard.current || event.target !== event.currentTarget) return;
            const first = event.currentTarget.querySelector<HTMLElement>('[role="menuitem"]:not([data-disabled])');
            first?.focus({ preventScroll: true });
          }}>
          {items.map((item) => item.separator
            ? <Menu.Separator className="interactive-menu-separator" key={item.id} />
            : <Menu.Item className="interactive-menu-item" key={item.id}
                disabled={item.disabled} onSelect={item.onSelect} data-destructive={item.destructive || undefined}>
                {item.icon && <span aria-hidden>{item.icon}</span>}{item.label}
              </Menu.Item>)}
        </Menu.Content>
      </Menu.Portal>
    </Menu.Root>
  );
}
