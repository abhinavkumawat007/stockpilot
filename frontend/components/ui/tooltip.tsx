"use client";

import * as Primitive from "@radix-ui/react-tooltip";
import type { ReactElement } from "react";

export function Tooltip({ content, children, side }: {
  content: string;
  children: ReactElement;
  side?: React.ComponentProps<typeof Primitive.Content>["side"];
}) {
  return (
    <Primitive.Provider delayDuration={400}>
      <Primitive.Root>
        <Primitive.Trigger asChild>{children}</Primitive.Trigger>
        <Primitive.Portal>
          <Primitive.Content className="ui-tooltip" side={side} sideOffset={7} collisionPadding={10}>
            {content}
          </Primitive.Content>
        </Primitive.Portal>
      </Primitive.Root>
    </Primitive.Provider>
  );
}
