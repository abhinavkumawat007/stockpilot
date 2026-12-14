"use client";

import * as Primitive from "@radix-ui/react-tooltip";
import { useState, type ReactElement } from "react";

export function Tooltip({ content, children, side, openOnPress = false }: {
  content: string;
  children: ReactElement;
  side?: React.ComponentProps<typeof Primitive.Content>["side"];
  openOnPress?: boolean;
}) {
  const [open, setOpen] = useState(false);
  return (
    <Primitive.Provider delayDuration={400}>
      <Primitive.Root open={openOnPress ? open : undefined} onOpenChange={openOnPress ? setOpen : undefined}>
        <Primitive.Trigger asChild onClick={openOnPress ? (event) => {
          event.preventDefault();
          setOpen(true);
        } : undefined}>{children}</Primitive.Trigger>
        <Primitive.Portal>
          <Primitive.Content className="ui-tooltip" side={side} sideOffset={7} collisionPadding={10}>
            {content}
          </Primitive.Content>
        </Primitive.Portal>
      </Primitive.Root>
    </Primitive.Provider>
  );
}
