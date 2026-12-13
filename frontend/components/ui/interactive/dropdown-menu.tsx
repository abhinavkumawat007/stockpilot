"use client";

import * as Menu from "@radix-ui/react-dropdown-menu";
import { useRef, type ReactElement, type ReactNode } from "react";
import "./interactive.css";

export type DropdownEntry = { id: string } & (
  { separator: true } |
  { separator?: false; label: string; icon?: ReactNode; disabled?: boolean; destructive?: boolean; onSelect: () => void }
);

export function DropdownMenu({ trigger, items }: { trigger: ReactElement; items: readonly DropdownEntry[] }) {
  const keyboard = useRef(false);
  return (
    <Menu.Root modal={false}>
      <Menu.Trigger asChild onPointerDown={() => { keyboard.current = false; }} onKeyDown={(event) => {
        if (["ArrowDown", "Enter", " "].includes(event.key)) keyboard.current = true;
      }}>{trigger}</Menu.Trigger>
      <Menu.Portal>
        <Menu.Content className="interactive-menu" align="end" sideOffset={6} collisionPadding={8}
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
