import { useEffect, useState } from "react";
import { listNotifications, markNotificationRead, type NotificationPublic } from "../api/client";

export function NotificationsPage() {
  const [items, setItems] = useState<NotificationPublic[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    let active = true;
    listNotifications()
      .then((res) => {
        if (active) setItems(res);
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, []);

  async function handleRead(id: string) {
    const updated = await markNotificationRead(id);
    setItems((prev) => prev.map((n) => (n.id === id ? updated : n)));
  }

  if (loading) return <div className="p-8 text-sm text-[#71717A]">Loading notifications...</div>;

  return (
    <div className="mx-auto w-full max-w-3xl px-6 py-8 space-y-6">
      <h1 className="text-2xl font-semibold text-[#F5F5F5]">Notifications</h1>
      {items.length === 0 ? (
        <div className="rounded-xl border border-[#262626] bg-[#090909] p-8 text-center text-sm text-[#71717A]">
          No notifications yet.
        </div>
      ) : (
        <div className="space-y-3">
          {items.map((n) => (
            <div
              key={n.id}
              className={`rounded-xl border p-4 flex items-start justify-between gap-4 ${
                n.is_read ? "border-[#262626] bg-[#0B0B0B]" : "border-[#3F3F46] bg-[#111111]"
              }`}
            >
              <div>
                <p className="text-sm font-medium text-[#F5F5F5]">{n.title}</p>
                <p className="mt-1 text-xs text-[#A1A1AA]">{n.body}</p>
              </div>
              {!n.is_read && (
                <button
                  type="button"
                  onClick={() => void handleRead(n.id)}
                  className="shrink-0 rounded border border-[#262626] px-2.5 py-1 text-xs text-[#A1A1AA] hover:bg-[#161616]"
                >
                  Mark read
                </button>
              )}
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
