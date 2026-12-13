"use client";

import * as Primitive from "@radix-ui/react-dialog";
import { X } from "lucide-react";
import type { ComponentProps, ReactNode } from "react";
import { IconButton } from "./button";

export const Dialog = Primitive.Root;
export const DialogTrigger = Primitive.Trigger;
export const DialogClose = Primitive.Close;

type ContentProps = ComponentProps<typeof Primitive.Content> & {
  title: string;
  description?: ReactNode;
  closeLabel?: string;
  closeDisabled?: boolean;
  hideTitle?: boolean;
  side?: "left" | "right";
};

export function DialogContent({
  title, description, closeLabel = "Close dialog", closeDisabled, hideTitle, side, className = "", children, ...props
}: ContentProps) {
  return (
    <Primitive.Portal>
      <Primitive.Overlay className="dialog-overlay" />
      <Primitive.Content
        className={`dialog-content ${className}`}
        data-side={side}
        {...(!description && { "aria-describedby": undefined })}
        {...props}
      >
        <Primitive.Title className={hideTitle ? "sr-only" : "dialog-title"}>{title}</Primitive.Title>
        {description && <Primitive.Description className="dialog-description">{description}</Primitive.Description>}
        <Primitive.Close asChild>
          <IconButton label={closeLabel} className="dialog-close" disabled={closeDisabled}><X size={18} /></IconButton>
        </Primitive.Close>
        {children}
      </Primitive.Content>
    </Primitive.Portal>
  );
}
