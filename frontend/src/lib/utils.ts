import { clsx, type ClassValue } from "clsx"
import { extendTailwindMerge } from "tailwind-merge"

const twMerge = extendTailwindMerge({
  extend: {
    theme: {
      radius: ["control", "card", "panel", "pill"],
      shadow: ["level-1", "level-2"],
      text: [
        "display-xl",
        "heading-lg",
        "heading-md",
        "body-lg",
        "body-md",
        "body-sm",
        "button-lg",
        "button-md",
        "code",
        "mono-eyebrow",
      ],
    },
  },
})

export function cn(...inputs: ClassValue[]) {
  return twMerge(clsx(inputs))
}
