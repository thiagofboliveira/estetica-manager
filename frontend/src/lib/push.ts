/** Web Push: inscreve este aparelho para receber avisos com o app fechado. */
import { api } from "@/lib/http/client";
import { notifyPermission, requestNotifyPermission } from "@/lib/notifications";

export type PushStatus = "unsupported" | "denied" | "off" | "on";

export function pushSupported(): boolean {
  return (
    "serviceWorker" in navigator && "PushManager" in window && typeof Notification !== "undefined"
  );
}

function urlBase64ToBytes(b64: string): Uint8Array<ArrayBuffer> {
  const padded = (b64 + "=".repeat((4 - (b64.length % 4)) % 4)).replace(/-/g, "+").replace(/_/g, "/");
  const raw = atob(padded);
  const out = new Uint8Array(new ArrayBuffer(raw.length));
  for (let i = 0; i < raw.length; i++) out[i] = raw.charCodeAt(i);
  return out;
}

async function currentSubscription(): Promise<PushSubscription | null> {
  const reg = await navigator.serviceWorker.getRegistration();
  return reg ? reg.pushManager.getSubscription() : null;
}

export async function getPushStatus(): Promise<PushStatus> {
  if (!pushSupported()) return "unsupported";
  if (notifyPermission() === "denied") return "denied";
  return (await currentSubscription()) ? "on" : "off";
}

async function sendToServer(sub: PushSubscription): Promise<void> {
  const json = sub.toJSON();
  await api.post<void>("/push/subscribe", { endpoint: json.endpoint, keys: json.keys });
}

/** Chamar a partir de um clique (o navegador exige gesto para pedir permissão). */
export async function enablePush(): Promise<PushStatus> {
  if (!pushSupported()) return "unsupported";
  if ((await requestNotifyPermission()) !== "granted") return getPushStatus();

  const reg = await navigator.serviceWorker.ready;
  let sub = await reg.pushManager.getSubscription();
  if (!sub) {
    const { public_key } = await api.get<{ public_key: string }>("/push/public-key");
    sub = await reg.pushManager.subscribe({
      userVisibleOnly: true,
      applicationServerKey: urlBase64ToBytes(public_key),
    });
  }
  await sendToServer(sub);
  return "on";
}

export async function disablePush(): Promise<PushStatus> {
  const sub = await currentSubscription();
  if (sub) {
    await api.post<void>("/push/unsubscribe", { endpoint: sub.endpoint }).catch(() => undefined);
    await sub.unsubscribe();
  }
  return getPushStatus();
}

/** Reenvia a inscrição existente ao servidor (cobre troca de conta/banco limpo). Silencioso. */
export async function syncPushSubscription(): Promise<void> {
  try {
    if (!pushSupported() || notifyPermission() !== "granted") return;
    const sub = await currentSubscription();
    if (sub) await sendToServer(sub);
  } catch {
    /* melhor esforço */
  }
}
