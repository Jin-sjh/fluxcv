import * as React from "react"
import { cva, type VariantProps } from "class-variance-authority"

import { cn } from "@/lib/utils"

const badgeVariants = cva(
  "inline-flex items-center rounded-full border border-hairline bg-hairline-soft px-2.5 py-0.5 text-xs font-medium text-body transition-colors focus:outline-none focus:ring-2 focus:ring-link focus:ring-offset-2",
  {
    variants: {
      variant: {
        default:
          "border-transparent bg-ink text-white shadow-none hover:bg-ink/85",
        secondary:
          "border-transparent bg-hairline-soft text-body hover:bg-hairline-soft",
        destructive:
          "border-transparent bg-error/10 text-error-deep hover:bg-error/10",
        outline: "border-hairline bg-elevated text-body",
      },
    },
    defaultVariants: {
      variant: "default",
    },
  }
)

export interface BadgeProps
  extends React.HTMLAttributes<HTMLDivElement>,
    VariantProps<typeof badgeVariants> {}

function Badge({ className, variant, ...props }: BadgeProps) {
  return (
    <div className={cn(badgeVariants({ variant }), className)} {...props} />
  )
}

export { Badge, badgeVariants }
