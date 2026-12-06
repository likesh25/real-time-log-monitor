import { useEffect, useRef, useState } from "react";
import { useQueryClient } from "@tanstack/react-query";

export type LiveStatus = "connecting" | "live" | "offline";

interface LiveState {
  status: LiveStatus;
  lastEventAt: string | null;
}

export function useLiveEvents(): LiveState {
  const queryClient = useQueryClient();
  const [status, setStatus] = useState<LiveStatus>("connecting");
  const [lastEventAt, setLastEventAt] = useState<string | null>(null);
  const reconnectAttempt = useRef(0);

  useEffect(() => {
    let socket: WebSocket | null = null;
    let disposed = false;
    let reconnectTimer: number | undefined;
    let pingTimer: number | undefined;
    let invalidateTimer: number | undefined;

    const invalidateSoon = () => {
      if (invalidateTimer !== undefined) return;
      invalidateTimer = window.setTimeout(() => {
        invalidateTimer = undefined;
        void queryClient.invalidateQueries();
      }, 500);
    };

    const connect = () => {
      const protocol = window.location.protocol === "https:" ? "wss" : "ws";
      socket = new WebSocket(`${protocol}://${window.location.host}/ws/live`);

      socket.onopen = () => {
        reconnectAttempt.current = 0;
        setStatus("live");
        pingTimer = window.setInterval(() => socket?.send("ping"), 25_000);
      };

      socket.onmessage = (event: MessageEvent<string>) => {
        try {
          const payload = JSON.parse(event.data) as { type?: string };
          if (payload.type === "pong") return;
          setLastEventAt(new Date().toISOString());
          invalidateSoon();
        } catch {
          // Ignore malformed frames from proxies.
        }
      };

      socket.onerror = () => socket?.close();

      socket.onclose = () => {
        if (pingTimer !== undefined) {
          window.clearInterval(pingTimer);
          pingTimer = undefined;
        }
        if (disposed) return;
        setStatus("offline");
        const delay = Math.min(30_000, 1_000 * 2 ** reconnectAttempt.current);
        reconnectAttempt.current += 1;
        reconnectTimer = window.setTimeout(connect, delay);
      };
    };

    connect();

    return () => {
      disposed = true;
      if (reconnectTimer !== undefined) window.clearTimeout(reconnectTimer);
      if (pingTimer !== undefined) window.clearInterval(pingTimer);
      if (invalidateTimer !== undefined) window.clearTimeout(invalidateTimer);
      socket?.close();
    };
  }, [queryClient]);

  return { status, lastEventAt };
}
