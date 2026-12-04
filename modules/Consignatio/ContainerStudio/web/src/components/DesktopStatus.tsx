import { useEffect, useState } from "react";
import { inDesktop } from "../transport";

export function DesktopStatus() {
  const [state, setState] = useState("starting");
  useEffect(() => {
    if (!inDesktop()) return;
    let live = true;
    async function check() {
      try {
        const { invoke } = await import("@tauri-apps/api/core");
        const info = await invoke<{ status: string }>("desktop_status");
        if (live) setState(info.status);
      } catch {
        if (live) setState("unavailable");
      }
    }
    void check();
    const timer = window.setInterval(() => void check(), 5000);
    return () => {
      live = false;
      window.clearInterval(timer);
    };
  }, []);
  if (!inDesktop()) return null;
  return (
    <div className="inline-note" role="status">
      Desktop backend: <strong>{state.replaceAll("_", " ")}</strong> · One workspace owner · Private process connection
    </div>
  );
}
