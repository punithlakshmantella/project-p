import { createContext, useCallback, useContext, useEffect, useRef, useState } from "react";
import { api, getStoredToken } from "../api/client";
import { useAuth } from "./AuthContext";
import { useToast } from "./ToastContext";

const WebSocketContext = createContext({
  notifications: [],
  unreadCount: 0,
  refreshTick: 0,
  connected: false,
  markAllRead: async () => {},
  reloadNotifications: async () => {},
});

export function WebSocketProvider({ children }) {
  const { user } = useAuth();
  const { addToast } = useToast();
  const [notifications, setNotifications] = useState([]);
  const [unreadCount, setUnreadCount] = useState(0);
  const [refreshTick, setRefreshTick] = useState(0);
  const [connected, setConnected] = useState(false);

  const wsRef = useRef(null);
  const retryRef = useRef(0);
  const timerRef = useRef(null);
  const pollRef = useRef(null);
  const openedOnceRef = useRef(false);
  const lastUnreadRef = useRef(0);

  const reloadNotifications = useCallback(async () => {
    if (!user) return;
    try {
      const res = await api.get("/notifications");
      const nextItems = res.data.items || [];
      const nextUnread = res.data.unread_count || 0;
      setNotifications(nextItems);
      setUnreadCount(nextUnread);
      if (nextUnread > lastUnreadRef.current && pollRef.current) {
        setRefreshTick((t) => t + 1);
      }
      lastUnreadRef.current = nextUnread;
    } catch {
      // Silent fallback on background notification fetch
    }
  }, [user]);

  const markAllRead = useCallback(async () => {
    if (!user) return;
    try {
      await api.put("/notifications/read", {});
      setNotifications((prev) => prev.map((n) => ({ ...n, read: true })));
      setUnreadCount(0);
      lastUnreadRef.current = 0;
    } catch {
      // Ignore transient error
    }
  }, [user]);

  useEffect(() => {
    if (!user) {
      setNotifications([]);
      setUnreadCount(0);
      setConnected(false);
      lastUnreadRef.current = 0;
      return undefined;
    }

    reloadNotifications();
    let cancelled = false;
    openedOnceRef.current = false;

    const startFallbackPolling = () => {
      if (pollRef.current || cancelled) return;
      pollRef.current = setInterval(() => {
        reloadNotifications();
      }, 15000);
    };

    const connect = () => {
      const token = getStoredToken();
      if (!token || cancelled) return;
      const proto = window.location.protocol === "https:" ? "wss:" : "ws:";
      const wsUrl = `${proto}//${window.location.host}/ws?token=${encodeURIComponent(token)}`;
      const ws = new WebSocket(wsUrl);
      wsRef.current = ws;

      ws.onopen = () => {
        openedOnceRef.current = true;
        retryRef.current = 0;
        setConnected(true);
        if (pollRef.current) {
          clearInterval(pollRef.current);
          pollRef.current = null;
        }
      };

      ws.onmessage = (event) => {
        try {
          const payload = JSON.parse(event.data);
          if (payload.type === "notification" && payload.data) {
            const n = payload.data;
            setNotifications((prev) => [n, ...prev]);
            setUnreadCount((c) => {
              const next = c + 1;
              lastUnreadRef.current = next;
              return next;
            });
            addToast({
              title: n.title || "Notification",
              message: n.message || "",
              type: n.kind === "rejected" ? "error" : "success",
            });
          } else if (payload.type === "refresh") {
            setRefreshTick((t) => t + 1);
          }
        } catch {
          // Ignore malformed WS frames
        }
      };

      ws.onclose = () => {
        setConnected(false);
        if (cancelled) return;
        // Fall back to lightweight polling when serverless hosting disables WS upgrades
        if (!openedOnceRef.current && retryRef.current >= 1) {
          startFallbackPolling();
          return;
        }
        const delay = Math.min(15000, 1000 * 2 ** retryRef.current);
        retryRef.current += 1;
        timerRef.current = setTimeout(connect, delay);
      };
    };

    connect();
    return () => {
      cancelled = true;
      if (timerRef.current) clearTimeout(timerRef.current);
      if (pollRef.current) {
        clearInterval(pollRef.current);
        pollRef.current = null;
      }
      if (wsRef.current) wsRef.current.close();
    };
  }, [user, addToast, reloadNotifications]);

  return (
    <WebSocketContext.Provider
      value={{ notifications, unreadCount, refreshTick, connected, markAllRead, reloadNotifications }}
    >
      {children}
    </WebSocketContext.Provider>
  );
}

export function useRealtime() {
  return useContext(WebSocketContext);
}
