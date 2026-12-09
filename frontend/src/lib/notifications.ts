/** Wrapper fino da Notification API (popup do navegador/sistema). */

export type NotifyPermission = NotificationPermission | "unsupported";

export function notifyPermission(): NotifyPermission {
  return typeof Notification === "undefined" ? "unsupported" : Notification.permission;
}

/** Precisa ser chamado a partir de um clique — navegadores bloqueiam pedido automático. */
export async function requestNotifyPermission(): Promise<NotifyPermission> {
  if (typeof Notification === "undefined") return "unsupported";
  return Notification.requestPermission();
}

export async function showSystemNotification(title: string, body: string, url = "/dashboard") {
  if (notifyPermission() !== "granted") return;
  const options: NotificationOptions = { body, icon: "/icon-192.png", tag: "new-booking" };
  // Em Android/PWA `new Notification()` é ignorado: só o service worker exibe.
  const reg = await navigator.serviceWorker?.getRegistration();
  if (reg) {
    await reg.showNotification(title, { ...options, data: { url } });
  } else {
    const n = new Notification(title, options);
    n.onclick = () => {
      window.focus();
      window.location.assign(url);
    };
  }
}
