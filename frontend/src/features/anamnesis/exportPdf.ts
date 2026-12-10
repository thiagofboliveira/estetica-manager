import type { AnamnesisQuestion, AnamnesisSubmission } from "./api";
import { formatAnswer } from "./formatAnswer";

const esc = (v: unknown) =>
  String(v ?? "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");

const fmtDate = (iso: string | null | undefined) =>
  iso ? new Date(iso).toLocaleString("pt-BR") : "—";

function buildHtml(sub: AnamnesisSubmission, questions: AnamnesisQuestion[], clinicName: string | null) {
  const rows = questions
    .map((q) => {
      const ans = sub.answers?.[q.id];
      const has = ans !== undefined && ans !== null && ans !== "";
      return `<div class="q"><div class="qt">${esc(q.title)}</div><div class="${has ? "a" : "a empty"}">${esc(
        formatAnswer(ans),
      )}</div></div>`;
    })
    .join("");

  const alerts = sub.has_risk_alerts
    ? `<div class="risk"><strong>Alertas clínicos identificados</strong><ul>${sub.risk_alerts_summary
        .map((a) => `<li>${esc(a)}</li>`)
        .join("")}</ul></div>`
    : "";

  // Só aceita imagem embutida (data:image): nunca carrega URL externa no documento.
  const sigImg =
    sub.signature_image && sub.signature_image.startsWith("data:image/")
      ? `<img class="sig" src="${esc(sub.signature_image)}" alt="Assinatura" />`
      : "";
  const signature =
    sub.signature_name || sigImg
      ? `<div class="sigbox">${sigImg}<div>Declaração confirmada por: <strong>${esc(
          sub.signature_name ?? "—",
        )}</strong></div></div>`
      : "";
  const tcle = sub.tcle_accepted
    ? `<p class="muted">Termo de consentimento (TCLE) aceito em ${esc(fmtDate(sub.tcle_accepted_at))}.</p>`
    : "";

  return `<!doctype html><html lang="pt-BR"><head><meta charset="utf-8">
<title>Anamnese - ${esc(sub.patient_name)}</title>
<style>
  @page { margin: 16mm; }
  * { box-sizing: border-box; }
  body { font-family: Arial, Helvetica, sans-serif; color: #1f2937; font-size: 12pt; margin: 0; }
  h1 { font-size: 18pt; margin: 0 0 4px; }
  .muted { color: #6b7280; font-size: 10pt; }
  .head { border-bottom: 2px solid #3b5846; padding-bottom: 10px; margin-bottom: 14px; }
  .q { border: 1px solid #d1d5db; border-radius: 6px; padding: 8px 10px; margin-bottom: 8px; break-inside: avoid; }
  .qt { font-size: 10pt; font-weight: bold; color: #374151; }
  .a { margin-top: 4px; white-space: pre-wrap; }
  .empty { color: #9ca3af; }
  .risk { border: 1px solid #b7791f; background: #fdf6e3; border-radius: 6px; padding: 8px 12px; margin-bottom: 12px; break-inside: avoid; }
  .risk ul { margin: 4px 0 0 18px; padding: 0; }
  .sigbox { margin-top: 18px; break-inside: avoid; }
  .sig { display: block; max-width: 280px; max-height: 110px; border-bottom: 1px solid #9ca3af; margin-bottom: 4px; }
</style></head><body>
<div class="head">
  <h1>Ficha de Anamnese</h1>
  ${clinicName ? `<div class="muted">${esc(clinicName)}</div>` : ""}
</div>
<p><strong>Paciente:</strong> ${esc(sub.patient_name)}${
    sub.patient_phone ? ` &nbsp;•&nbsp; <strong>Telefone:</strong> ${esc(sub.patient_phone)}` : ""
  }<br><span class="muted">Preenchida em ${esc(fmtDate(sub.submitted_at))}</span></p>
${alerts}${rows}${signature}${tcle}
</body></html>`;
}

/**
 * Abre a impressão do navegador com a ficha formatada; "Salvar como PDF" gera o arquivo.
 * Usa um iframe oculto (não um popup, que celulares bloqueiam) e dá à página o título
 * do documento enquanto imprime, para o nome sugerido do arquivo sair certo.
 */
export function printAnamnesisPdf(
  sub: AnamnesisSubmission,
  questions: AnamnesisQuestion[],
  clinicName: string | null,
): void {
  const iframe = document.createElement("iframe");
  iframe.setAttribute("aria-hidden", "true");
  iframe.style.cssText = "position:fixed;right:0;bottom:0;width:0;height:0;border:0;";
  const previousTitle = document.title;

  const cleanup = () => {
    document.title = previousTitle;
    iframe.remove();
  };

  iframe.onload = () => {
    const win = iframe.contentWindow;
    if (!win) return cleanup();
    document.title = `Anamnese - ${sub.patient_name}`;
    win.addEventListener("afterprint", cleanup, { once: true });
    win.focus();
    win.print();
  };
  iframe.srcdoc = buildHtml(sub, questions, clinicName);
  document.body.appendChild(iframe);
}
