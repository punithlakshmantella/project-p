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

  const reloadNotifications = useCallback(async () => {
    if (!user) return;
    try {
      const res = await api.get("/notifications");
      setNotifications(res.data.items || []);
      setUnreadCount(res.data.unread_count || 0);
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
    } catch {
      // Ignore transient error
    }
  }, [user]);

  useEffect(() => {
    if (!user) {
      setNotifications([]);
      setUnreadCount(0);
      setConnected(false);
      return undefined;
    }

    reloadNotifications();
    let cancelled = false;

    const connect = () => {
      const token = getStoredToken();
      if (!token || cancelled) return;
      const proto = window.location.protocol === "https:" ? "wss:" : "ws:";
      const wsUrl = `${proto}//${window.location.host}/ws?token=${encodeURIComponent(token)}`;
      const ws = new WebSocket(wsUrl);
      wsRef.current = ws;

      ws.onopen = () => {
        retryRef.current = 0;
        setConnected(true);
      };

      ws.onmessage = (event) => {
        try {
          const payload = JSON.parse(event.data);
          if (payload.type === "notification" && payload.data) {
            const n = payload.data;
            setNotifications((prev) => [n, ...prev]);
            setUnreadCount((c) => c + 1);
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
        const delay = Math.min(15000, 1000 * 2 ** retryRef.current);
        retryRef.current += 1;
        timerRef.current = setTimeout(connect, delay);
      };
    };

    connect();
    return () => {
      cancelled = true;
      if (timerRef.current) clearTimeout(timerRef.current);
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
