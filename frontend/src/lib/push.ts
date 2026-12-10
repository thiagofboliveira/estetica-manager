/** Web Push: inscreve este aparelho para receber avisos com o app fechado. */
import { api } from "@/lib/http/client";
import { notifyPermission, requestNotifyPermission } from "@/lib/notifications";

export type PushStatus = "unsupported" | "denied" | "off" | "on";

const OPT_OUT_KEY = "estetica:push-opt-out";
const ASKED_KEY = "estetica:push-asked";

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
  localStorage.removeItem(OPT_OUT_KEY);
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
  localStorage.setItem(OPT_OUT_KEY, "1");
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

/**
 * Ativa o aviso por padrão. O navegador só deixa pedir permissão após um gesto,
 * então o pedido sai no primeiro toque na tela (uma vez por aparelho). Quem já
 * deu permissão é inscrita sem perguntar nada; quem desativou ou negou não é
 * incomodada de novo. Devolve uma função que cancela o listener.
 */
export function autoEnablePush(onChange: (s: PushStatus) => void): () => void {
  if (!pushSupported() || localStorage.getItem(OPT_OUT_KEY)) return () => undefined;
  const perm = notifyPermission();
  if (perm === "denied") return () => undefined;

  const run = () => enablePush().then(onChange, () => undefined);

  if (perm === "granted") {
    void getPushStatus().then((st) => (st === "off" ? run() : onChange(st)));
    return () => undefined;
  }
  if (localStorage.getItem(ASKED_KEY)) return () => undefined;

  const onGesture = () => {
    localStorage.setItem(ASKED_KEY, "1");
    void run();
  };
  window.addEventListener("pointerdown", onGesture, { once: true });
  return () => window.removeEventListener("pointerdown", onGesture);
}
