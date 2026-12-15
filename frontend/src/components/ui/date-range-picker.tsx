"use client"

import * as React from "react"
import dynamic from "next/dynamic"

interface DateRangePickerProps {
  value: string
  onChange: (value: string) => void
  placeholder?: string
  startPlaceholder?: string
  endPlaceholder?: string
  className?: string
}

function DateRangePickerInner({
  value,
  onChange,
  placeholder,
  startPlaceholder = "开始时间",
  endPlaceholder = "结束时间",
  className,
}: DateRangePickerProps) {
  const [mounted, setMounted] = React.useState(false)

  React.useEffect(() => {
    setMounted(true)
  }, [])

  if (!mounted) {
    return (
      <input
        type="text"
        className={`h-10 px-3 rounded-md border border-slate-200 ${className || ""}`}
        placeholder={placeholder ?? `${startPlaceholder} - ${endPlaceholder}`}
        value={value}
        onChange={(e) => onChange(e.target.value)}
        style={{ width: "100%" }}
      />
    )
  }

  return (
    <input
      type="text"
      className={`h-10 px-3 rounded-md border border-slate-200 focus:outline-none focus:ring-2 focus:ring-blue-500 ${className || ""}`}
      placeholder={placeholder ?? `${startPlaceholder} - ${endPlaceholder}`}
      value={value}
      onChange={(e) => onChange(e.target.value)}
      style={{ width: "100%" }}
    />
  )
}

export const DateRangePicker = dynamic(
  () => Promise.resolve(DateRangePickerInner),
  { ssr: false }
)
