// Byline: Micah · 2026-11-21. Use the existing Platform API queue and schedule.
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { studioApi, studioKeys } from "@/lib/studio-client";

type QueueAction = { kind: "queue" | "unqueue"; packageId: string } | { kind: "run" | "enable" | "disable" };

export function useProcessingQueue() {
  const client = useQueryClient();
  const queue = useQuery({
    queryKey: studioKeys.processingQueue(),
    queryFn: ({ signal }) => studioApi.processingQueue(signal),
    retry: false,
    refetchInterval: 15_000,
  });
  const schedule = useQuery({
    queryKey: studioKeys.queueSchedule(),
    queryFn: ({ signal }) => studioApi.queueSchedule(signal),
    enabled: queue.data?.defined === true && !queue.isError,
    retry: false,
    refetchInterval: 15_000,
  });
  const action = useMutation({
    mutationFn: async (change: QueueAction) => {
      if (change.kind === "queue") {
        const receipt = await studioApi.queuePackage(change.packageId);
        if (receipt.package_id !== change.packageId || !receipt.processing_queued_at) {
          throw new Error(
            "The server did not confirm a queue mark for this package. Check the refreshed queue before trying again."
          );
        }
        const scheduleError =
          receipt.schedule && "state" in receipt.schedule && receipt.schedule.state === "error"
            ? (receipt.schedule.error ?? "Schedule status is unavailable.")
            : null;
        return scheduleError
          ? `Package queued, but the schedule could not be read: ${scheduleError}`
          : "Package queued.";
      }
      if (change.kind === "unqueue") {
        await studioApi.unqueuePackage(change.packageId);
        return "Queue mark removed. Any run already started was not canceled.";
      }
      if (change.kind === "run") {
        const receipt = await studioApi.runQueueNow();
        return receipt.triggered
          ? "Queue trigger accepted. The worker reports when a run starts."
          : "Queue was not triggered.";
      }
      await studioApi.switchQueueSchedule(change.kind === "enable");
      return change.kind === "enable"
        ? "Recurring queue enabled."
        : "Recurring queue disabled. In-flight runs continue.";
    },
    onSettled: () => client.invalidateQueries({ queryKey: studioKeys.processingQueue() }),
  });
  return { queue, schedule, action };
}
