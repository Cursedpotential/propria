import { cn } from "@/lib/utils";

function Skeleton({ className, ...props }: React.ComponentProps<"div">) {
  return (
    <div
      data-slot="skeleton"
      className={cn("bg-pw-surface-hover animate-pulse rounded-pw-control", className)}
      {...props}
    />
  );
}

export { Skeleton };
