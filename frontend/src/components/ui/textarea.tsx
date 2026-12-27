import * as React from "react"

import { cn } from "@/lib/utils"

const Textarea = React.forwardRef<
  HTMLTextAreaElement,
  React.ComponentProps<"textarea">
>(({ className, ...props }, ref) => {
  return (
    <textarea
      className={cn(
        "flex min-h-[60px] w-full rounded-md border border-hairline bg-elevated px-3 py-2 text-base text-ink shadow-none placeholder:text-faint focus-visible:border-link focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-link/20 disabled:cursor-not-allowed disabled:bg-hairline-soft disabled:opacity-50 md:text-sm",
        className
      )}
      ref={ref}
      {...props}
    />
  )
})
Textarea.displayName = "Textarea"

export { Textarea }
