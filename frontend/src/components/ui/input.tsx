import * as React from "react"

import { cn } from "@/lib/utils"

const Input = React.forwardRef<HTMLInputElement, React.ComponentProps<"input">>(
  ({ className, type, ...props }, ref) => {
    return (
      <input
        type={type}
        className={cn(
          "flex h-10 w-full rounded-md border border-hairline bg-elevated px-3 py-2 text-sm text-ink shadow-none transition-colors file:border-0 file:bg-transparent file:text-sm file:font-medium file:text-ink placeholder:text-faint focus-visible:border-link focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-link/20 disabled:cursor-not-allowed disabled:bg-hairline-soft disabled:opacity-50",
          className
        )}
        ref={ref}
        {...props}
      />
    )
  }
)
Input.displayName = "Input"

export { Input }
