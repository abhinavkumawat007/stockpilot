"use client";

import type { ComponentProps } from "react";
import { DialogContent } from "./dialog";

export { Dialog as Sheet, DialogTrigger as SheetTrigger, DialogClose as SheetClose } from "./dialog";

export function SheetContent(props: ComponentProps<typeof DialogContent>) {
  return <DialogContent side="right" closeLabel="Close sheet" {...props} />;
}
