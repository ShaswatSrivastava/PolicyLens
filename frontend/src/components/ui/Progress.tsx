import { cn } from "@/utils/cn";

export function Progress({
  value,
  className,
  barClassName,
}: {
  value: number;
  className?: string;
  barClassName?: string;
}) {
  const clamped = Math.max(0, Math.min(100, value));
  return (
    <div
      className={cn(
        "h-2 w-full overflow-hidden rounded-full bg-[#EFE9E0]",
        className
      )}
    >
      <div
        className={cn(
          "h-full rounded-full bg-[#138808] transition-all duration-300",
          barClassName
        )}
        style={{ width: `${clamped}%` }}
      />
    </div>
  );
}
