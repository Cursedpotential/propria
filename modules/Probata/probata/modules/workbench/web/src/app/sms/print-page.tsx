// Byline: OpenCode · GLM 5.3 · 2026-12-22
// Print page for SMS exports — reads the SQLite-backed export and renders a clean print view.
"use client";
import "./print.css";

import { useEffect, useState } from "react";
import { useParams } from "@tanstack/react-router";
import { fetchSmsExport } from "@/lib/platform-workbench-api";

function formatDate(dateString: string | null | undefined) {
  if (!dateString) return "";
  try {
    const date = new Date(dateString);
    if (isNaN(date.getTime())) return "";
    return date.toLocaleString(undefined, { month: "short", day: "numeric", year: "numeric", hour: "numeric", minute: "2-digit", hour12: true });
  } catch {
    return "";
  }
}

function formatPhoneNumber(number: string | null | undefined) {
  if (!number) return "Unknown";
  const cleaned = number.replace(/\D/g, "");
  if (cleaned.length === 11 && cleaned.startsWith("1")) {
    return `+1 (${cleaned.slice(1, 4)}) ${cleaned.slice(4, 7)}-${cleaned.slice(7)}`;
  }
  if (cleaned.length === 10) {
    return `(${cleaned.slice(0, 3)}) ${cleaned.slice(3, 6)}-${cleaned.slice(6)}`;
  }
  return number;
}

function formatDuration(seconds: number) {
  const mins = Math.floor(seconds / 60);
  const secs = seconds % 60;
  return `${mins}:${secs.toString().padStart(2, "0")}`;
}

function getCallTypeInfo(type: number) {
  switch (type) {
    case 1: return { label: "Incoming", icon: "↓" };
    case 2: return { label: "Outgoing", icon: "↑" };
    case 3: return { label: "Missed", icon: "✕" };
    case 4: return { label: "Voicemail", icon: "⊙" };
    case 5: return { label: "Rejected", icon: "✕" };
    case 6: return { label: "Refused", icon: "✕" };
    default: return { label: "Call", icon: "☎" };
  }
}

export default function SmsPrintPage() {
  const { exportId } = useParams({ from: "/sms/print/$exportId" });
  const [data, setData] = useState<{ meta: Record<string, string>; items: any[] } | null>(null);
  const [loading, setLoading] = useState(true);
  const [mediaLoaded, setMediaLoaded] = useState(false);
  const [loadedCount, setLoadedCount] = useState(0);
  const [totalMedia, setTotalMedia] = useState(0);
  const printTriggeredRef = useState({ current: false })[0];

  useEffect(() => {
    async function load() {
      try {
        const result = await fetchSmsExport(exportId);
        setData(result);
      } catch (error) {
        console.error("Failed to load export:", error);
      } finally {
        setLoading(false);
      }
    }
    load();
  }, [exportId]);

  useEffect(() => {
    if (!data || mediaLoaded) return;
    const mediaCount = data.items.filter(item => item.media_type).length;
    setTotalMedia(mediaCount);
    if (mediaCount === 0) {
      setTimeout(() => {
        if (!printTriggeredRef.current) {
          printTriggeredRef.current = true;
          setMediaLoaded(true);
          window.print();
        }
      }, 500);
    }
  }, [data, mediaLoaded]);

  useEffect(() => {
    if (mediaLoaded || !data) return;
    const checkInterval = setInterval(() => {
      const images = document.querySelectorAll(".print-message-media img");
      const videos = document.querySelectorAll(".print-message-media video");
      const allMedia = [...images, ...videos];
      if (allMedia.length === 0) return;
      const loaded = allMedia.filter((el): el is HTMLImageElement | HTMLVideoElement => {
        if (el.tagName === "IMG") return (el as HTMLImageElement).complete && (el as HTMLImageElement).naturalHeight !== 0;
        if (el.tagName === "VIDEO") return (el as HTMLVideoElement).readyState >= 2;
        return false;
      });
      setLoadedCount(loaded.length);
      if (loaded.length === allMedia.length) {
        clearInterval(checkInterval);
        if (!printTriggeredRef.current) {
          printTriggeredRef.current = true;
          setMediaLoaded(true);
          setTimeout(() => window.print(), 500);
        }
      }
    }, 100);
    const timeoutId = setTimeout(() => {
      clearInterval(checkInterval);
      if (!printTriggeredRef.current) {
        printTriggeredRef.current = true;
        setMediaLoaded(true);
        window.print();
      }
    }, 60000);
    return () => { clearInterval(checkInterval); clearTimeout(timeoutId); };
  }, [data, mediaLoaded]);

  if (loading) {
    return (
      <div className="print-loading">
        <div className="spinner-border" role="status"><span className="visually-hidden">Loading…</span></div>
        <p>Loading export…</p>
      </div>
    );
  }

  if (!data) {
    return <p role="alert">Export not found.</p>;
  }

  const meta = data.meta;
  const messages = data.items;
  const contactName = meta.contact_name || formatPhoneNumber(meta.address);

  return (
    <div className="print-view">
      {!mediaLoaded && totalMedia > 0 && (
        <div className="print-loading-overlay">
          <div className="print-loading-content">
            <div className="spinner-border mb-3" role="status"><span className="visually-hidden">Loading…</span></div>
            <h4>Preparing PDF…</h4>
            <p>Loading media: {loadedCount} of {totalMedia}</p>
            <div className="progress" style={{ width: "300px" }}>
              <div className="progress-bar" role="progressbar" style={{ width: `${totalMedia ? (loadedCount / totalMedia) * 100 : 0}%` }} aria-valuenow={loadedCount} aria-valuemin={0} aria-valuemax={totalMedia} />
            </div>
          </div>
        </div>
      )}

      <div className="print-header">
        <h1>Conversation with {contactName}</h1>
        <p className="print-address">{formatPhoneNumber(meta.address)}</p>
        <p className="print-meta">{messages.length} items • Exported on {new Date().toLocaleDateString(undefined, { year: "numeric", month: "long", day: "numeric" })}</p>
      </div>

      <div className="print-messages">
        {messages.length > 0 ? messages.map((item) => {
          const message = item.message || item;
          const call = item.call;

          if (call) {
            const typeInfo = getCallTypeInfo(call.type);
            return (
              <div key={call.id} className="print-message print-call">
                <div className="print-message-bubble">
                  <div className="print-call-info">
                    <span className="print-call-icon">{typeInfo.icon}</span>
                    <span className="print-call-label">{typeInfo.label} Call</span>
                    {call.duration > 0 && <span className="print-call-duration"> • {formatDuration(call.duration)}</span>}
                  </div>
                  <div className="print-message-time">{formatDate(call.date)}</div>
                </div>
              </div>
            );
          }

          const isSent = message.type === 2;
          const messageClass = isSent ? "print-message sent" : "print-message received";
          const hasBody = message.body != null && message.body !== "";
          // For received messages: show both name and number
          const senderName = message.sender || message.contact_name;
          const senderNumber = formatPhoneNumber(message.addresses?.[0]);

          return (
            <div key={message.id} className={messageClass}>
              <div className="print-message-bubble">
                {!isSent && senderName && <div className="print-sender-name">{senderName}</div>}
                {!isSent && senderNumber && <div className="print-sender-number">{senderNumber}</div>}
                {hasBody && <div className="print-message-body">{message.body}</div>}
                {message.media_type && (
                  <div className="print-message-media">
                    {message.media_type.startsWith("image/") && (
                      <div className={message.media_type === "image/gif" ? "print-gif-container" : ""}>
                        <img src={`${window.location.origin}/v1/sms/tables/${meta.table}/attachments/${btoa(message.id).replace(/=/g, "").replace(/\+/g, "-").replace(/\//g, "_")}/0`} alt="Message attachment" />
                        {message.media_type === "image/gif" && <div className="print-gif-overlay"><div className="print-gif-label">GIF (First Frame)</div></div>}
                      </div>
                    )}
                    {message.media_type.startsWith("video/") && (
                      <div className="print-video-container">
                        <video src={`${window.location.origin}/v1/sms/tables/${meta.table}/attachments/${btoa(message.id).replace(/=/g, "").replace(/\+/g, "-").replace(/\//g, "_")}/0`} preload="metadata" />
                        <div className="print-video-overlay"><div className="print-video-label">Video (First Frame)</div></div>
                      </div>
                    )}
                    {message.media_type.startsWith("audio/") && <div className="print-media-placeholder">🎵 Audio attachment</div>}
                  </div>
                )}
                {!hasBody && !message.media_type && <div className="print-message-body" style={{ color: "#999", fontStyle: "italic" }}>(Empty message)</div>}
                <div className="print-message-time">{formatDate(message.date)}</div>
              </div>
            </div>
          );
        }) : <p className="text-center text-muted">No messages to display</p>}
      </div>
    </div>
  );
}