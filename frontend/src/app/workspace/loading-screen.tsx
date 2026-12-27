import { Loader2 } from "lucide-react";

/** 进入工作区 / 加载简历时的整页加载态。 */
export function WorkspaceLoadingScreen({ label }: { label: string }) {
  return (
    <main className="flex min-h-screen items-center justify-center bg-[#f3f5f9] px-4">
      <div
        role="status"
        aria-live="polite"
        className="flex flex-col items-center gap-3 text-slate-600"
      >
        <Loader2 className="h-8 w-8 animate-spin text-[#2563EB]" aria-hidden="true" />
        <p className="text-sm font-medium">{label}</p>
      </div>
    </main>
  );
}

/** 面板内的局部加载提示。 */
export function InlineLoading({ label }: { label: string }) {
  return (
    <p role="status" className="flex items-center gap-2 text-sm text-slate-600">
      <Loader2 className="h-4 w-4 animate-spin text-[#2563EB]" aria-hidden="true" />
      {label}
    </p>
  );
}
