"use client";

import * as Primitive from "@radix-ui/react-tabs";
import type { ComponentProps } from "react";

export const Tabs = Primitive.Root;
export const TabsTrigger = Primitive.Trigger;
export const TabsContent = Primitive.Content;

export function TabsList({ className = "", ...props }: ComponentProps<typeof Primitive.List>) {
  return <Primitive.List className={`tabs-list ${className}`} {...props} />;
}
