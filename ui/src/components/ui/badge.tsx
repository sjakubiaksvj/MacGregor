import { cva, type VariantProps } from "class-variance-authority";
import type * as React from "react";
import { cn } from "@/lib/utils";

// shadcn/ui Badge, re-tuned for verdict and severity chips. Colour always ships with a label and an icon.
const badgeVariants = cva(
  "inline-flex items-center gap-1.5 rounded-full border px-2.5 py-0.5 text-xs font-semibold leading-5 whitespace-nowrap",
  {
    variants: {
      tone: {
        driver: "border-forest/30 bg-forest-soft text-forest",
        myth: "border-cargo/30 bg-cargo-soft text-cargo-ink",
        partial: "border-steel/30 bg-steel-soft text-steel",
        cannot: "border-line-strong bg-fog-soft text-ink-2",
        raw: "border-line-strong bg-card text-ink-2",
        neutral: "border-line bg-wash text-ink-2",
      },
    },
    defaultVariants: { tone: "neutral" },
  },
);

export interface BadgeProps extends React.HTMLAttributes<HTMLSpanElement>, VariantProps<typeof badgeVariants> {}

export function Badge({ className, tone, ...props }: BadgeProps) {
  return <span className={cn(badgeVariants({ tone }), className)} {...props} />;
}
