"use client";

import * as Primitive from "@radix-ui/react-tabs";
import { LayoutGroup, LazyMotion } from "motion/react";
import * as m from "motion/react-m";
import { useId, type ComponentProps } from "react";
import { indicatorSpring } from "@/components/animations/presets";
import { useReducedMotion } from "@/components/animations/use-reduced-motion";

const loadLayoutFeatures = () => import("motion/react").then((module) => module.domMax);

export const Tabs = Primitive.Root;
export const TabsContent = Primitive.Content;

export function TabsList({ className = "", ...props }: ComponentProps<typeof Primitive.List>) {
  const group = useId();
  return (
    <LazyMotion features={loadLayoutFeatures} strict>
      <LayoutGroup id={group}>
        <Primitive.List className={`tabs-list ${className}`} {...props} />
      </LayoutGroup>
    </LazyMotion>
  );
}

// Radix passes the selected state through asChild, including for uncontrolled tabs.
function TabButton({ children, ...props }: ComponentProps<"button"> & { "data-state"?: string }) {
  const reduced = useReducedMotion();
  return (
    <button {...props}>
      {children}
      {props["data-state"] === "active" && (
        reduced ? <span aria-hidden className="tab-indicator" /> :
          <m.span aria-hidden className="tab-indicator" layoutId="underline" transition={indicatorSpring} />
      )}
    </button>
  );
}

export function TabsTrigger({ children, asChild, ...props }: ComponentProps<typeof Primitive.Trigger>) {
  return (
    <Primitive.Trigger {...props} asChild>
      {asChild ? children : <TabButton>{children}</TabButton>}
    </Primitive.Trigger>
  );
}
