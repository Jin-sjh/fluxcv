"use client"

import * as React from "react"
import dynamic from "next/dynamic"
import type { Dayjs } from "dayjs"
import dayjs from "dayjs"
import "dayjs/locale/zh-cn"

interface DateRangePickerProps {
  value: string
  onChange: (value: string) => void
  startPlaceholder?: string
  endPlaceholder?: string
  className?: string
}

function DateRangePickerInner({
  value,
  onChange,
  startPlaceholder = "开始时间",
  endPlaceholder = "结束时间",
  className,
}: DateRangePickerProps) {
  const [mounted, setMounted] = React.useState(false)

  React.useEffect(() => {
    setMounted(true)
  }, [])

  const parseDate = (str: string): Dayjs | null => {
    if (!str) return null
    const match = str.match(/(\d{4})[./-](\d{1,2})/)
    if (match) {
      return dayjs(`${match[1]}-${match[2].padStart(2, "0")}`, "YYYY-MM")
    }
    return null
  }

  const parseDateRange = (str: string): [Dayjs | null, Dayjs | null] | null => {
    if (!str) return null
    const parts = str.split(" - ").map(s => s.trim())
    const start = parseDate(parts[0])
    const end = parseDate(parts[1])
    if (start || end) {
      return [start, end]
    }
    return null
  }

  const [dates, setDates] = React.useState<[Dayjs | null, Dayjs | null] | null>(parseDateRange(value))

  React.useEffect(() => {
    setDates(parseDateRange(value))
  }, [value])

  const handleChange = (dates: [Dayjs | null, Dayjs | null] | null) => {
    setDates(dates)
    if (dates && dates[0] && dates[1]) {
      const startStr = dates[0].format("YYYY.MM")
      const endStr = dates[1].format("YYYY.MM")
      onChange(`${startStr} - ${endStr}`)
    } else if (dates && dates[0]) {
      onChange(dates[0].format("YYYY.MM"))
    } else {
      onChange("")
    }
  }

  if (!mounted) {
    return (
      <input
        type="text"
        className={`h-10 px-3 rounded-md border border-slate-200 ${className || ""}`}
        placeholder={`${startPlaceholder} - ${endPlaceholder}`}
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
      placeholder={`${startPlaceholder} - ${endPlaceholder}`}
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
