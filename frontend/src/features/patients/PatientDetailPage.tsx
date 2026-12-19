import { formatPhoneBR } from "@/lib/format/phone";
import { useState } from "react";
import { toast } from "@/ui/ToastContext";
import { useNavigate, useParams, useSearchParams } from "react-router-dom";
import { AsyncBoundary } from "@/ui/AsyncBoundary";
import { PatientForm, type PatientFormValues } from "./PatientForm";
import { useAnonymizePatient, useOptOutPatient, usePatient, useUpdatePatient } from "./hooks";
import { usePatientAnamnesis, useGenerateSubmissionToken, useAnamnesisTemplate } from "@/features/anamnesis/hooks";
import { answerRows } from "@/features/anamnesis/formatAnswer";
import { IconAlertTriangle, IconCheck, IconCopy } from "@/ui/icons";
import { patientsApi } from "./api";
import { PatientPhotosGallery } from "./PatientPhotosGallery";
import { usePatientPhotos } from "./usePatientPhotos";
import { PatientTimelineTab } from "./PatientTimelineTab";
import { EvaluationsTab } from "@/features/evaluations/EvaluationsTab";
import { PatientLoyaltyTab } from "@/features/loyalty/PatientLoyaltyTab";
import { useFeatureEnabled } from "@/features/plan-features/usePlanFeatures";
import { toWhatsAppUrl } from "@/lib/whatsapp";
import { confirmDialog } from "@/ui/confirmDialog";

type Tab = "data" | "history" | "anamnesis" | "evaluations" | "photos" | "loyalty" | "timeline";

export function PatientDetailPage() {
  const { id = "" } = useParams();
  const navigate = useNavigate();
  const query = usePatient(id);
  const update = useUpdatePatient(id);
  const anonymize = useAnonymizePatient(id);
  const optOut = useOptOutPatient(id);
  const anamnesisQuery = usePatientAnamnesis(id);
  const templateQuery = useAnamnesisTemplate();
  const generateTokenMut = useGenerateSubmissionToken();
  const photosQuery = usePatientPhotos(id);

  // ?aba=anamnese (vindo do botão "Ver anamnese" da agenda) abre direto na ficha.
  const [searchParams] = useSearchParams();
  const vipEnabled = useFeatureEnabled("vip_club");
  const [tab, setTab] = useState<Tab>(searchParams.get("aba") === "anamnese" ? "anamnesis" : "data");
  const [exporting, setExporting] = useState(false);
  const [copiedAnamnesis, setCopiedAnamnesis] = useState(false);

  async function handleSubmit(values: PatientFormValues) {
    await update.mutateAsync({
      name: values.name,
      phone: values.phone || null,
      email: values.email || null,
      birth_date: values.birth_date || null,
      notes: values.notes || null,
      consent_whatsapp: values.consent_whatsapp,
      gender: values.gender || null,
    });
  }

  async function handleExport() {
    setExporting(true);
    try {
      const data = await patientsApi.exportData(id);
      const blob = new Blob([JSON.stringify(data, null, 2)], { type: "application/json" });
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = `paciente_${id}_lgpd.json`;
      a.click();
      URL.revokeObjectURL(url);
    } catch {
      toast.error("Erro ao exportar dados do paciente.");
    } finally {
      setExporting(false);
    }
  }

  async function handleOptOut() {
    if (await confirmDialog("Deseja registrar o Opt-Out de comunicações por WhatsApp para esta paciente?")) {
      await optOut.mutateAsync();
    }
  }

  async function handleAnonymize() {
    if (
      await confirmDialog(
        "Atenção: a anonimização é irreversível. Ela apaga nome, telefone, e-mail, observações, fichas de anamnese, avaliações e fotos desta paciente. As vendas ficam, sem o nome, para a contabilidade. Confirmar?"
      )
    ) {
      await anonymize.mutateAsync();
      navigate("/pacientes");
    }
  }

  return (
    <div className="page">
      <AsyncBoundary
        query={query}
        skeleton={<p>Carregando paciente…</p>}
        empty={<p>Paciente não encontrada.</p>}
        isEmpty={(p) => p == null}
      >
        {(patient) => {
          const whatsappUrl = patient.consent_whatsapp
            ? toWhatsAppUrl(patient.phone, `Olá, ${patient.name}!`)
            : null;

          const anamnesisList = anamnesisQuery.data || [];
          const allRiskAlerts = Array.from(
            new Set(
              anamnesisList
                .filter((s) => s.has_risk_alerts)
                .flatMap((s) => s.risk_alerts_summary)
            )
          );

          async function handleCopyAnamnesis() {
            try {
              const res = await generateTokenMut.mutateAsync({
                patient_id: patient.id,
                patient_name: patient.name,
                patient_phone: patient.phone || undefined,
              });
              const url = `${window.location.origin}/anamnese/${res.public_token}`;
              await navigator.clipboard.writeText(url);
              setCopiedAnamnesis(true);
              setTimeout(() => setCopiedAnamnesis(false), 2500);
            } catch {
              toast.error("Não foi possível gerar o link de anamnese no momento.");
            }
          }

          return (
            <>
              <header className="patient-header">
                <div className="patient-header__info">
                  <div className="patient-header__avatar">
                    {patient.name.charAt(0).toUpperCase()}
                  </div>
                  <div>
                    <div style={{ display: "flex", alignItems: "center", gap: "10px", flexWrap: "wrap" }}>
                      <h1 className="patient-header__name" style={{ margin: 0 }}>{patient.name}</h1>
                      {vipEnabled && (
                      <span
                        style={{
                          fontSize: "0.8rem",
                          fontWeight: 700,
                          padding: "3px 10px",
                          borderRadius: "16px",
                          background:
                            patient.vip_tier === "DIAMOND"
                              ? "#eef3ef"
                              : patient.vip_tier === "GOLD"
                              ? "#fef9c3"
                              : patient.vip_tier === "SILVER"
                              ? "#f3efe9"
                              : "#f6ecd5",
                          color:
                            patient.vip_tier === "DIAMOND"
                              ? "#0369a1"
                              : patient.vip_tier === "GOLD"
                              ? "#854d0e"
                              : patient.vip_tier === "SILVER"
                              ? "#4a443d"
                              : "#8a5a14",
                          border: "1px solid currentColor",
                        }}
                      >
                        {patient.vip_tier === "DIAMOND"
                          ? "Diamante VIP"
                          : patient.vip_tier === "GOLD"
                          ? "Ouro"
                          : patient.vip_tier === "SILVER"
                          ? "Prata"
                          : "Bronze"}
                      </span>
                      )}
                    </div>
                    <p className="patient-header__meta">
                      {patient.phone ? formatPhoneBR(patient.phone) : "Sem telefone"}
                      {patient.email ? ` • ${patient.email}` : ""}
                      {vipEnabled && patient.loyalty_points ? ` • ${patient.loyalty_points} pontos` : ""}
                    </p>
                  </div>
                </div>

                <div className="patient-header__actions">
                  {whatsappUrl ? (
                    <a
                      href={whatsappUrl}
                      target="_blank"
                      rel="noreferrer"
                      className="button button--whatsapp tap-target"
                    >
                      Chamar no WhatsApp
                    </a>
                  ) : (
                    <button
                      type="button"
                      disabled
                      className="button button--secondary tap-target"
                      title={
                        !patient.phone
                          ? "Cadastre o telefone do paciente"
                          : "Paciente não autorizou contato por WhatsApp"
                      }
                    >
                      WhatsApp desabilitado {!patient.consent_whatsapp ? "(sem consentimento)" : ""}
                    </button>
                  )}

                  <button
                    type="button"
                    onClick={() => navigate(`/vendas/nova?patient_id=${patient.id}`)}
                    className="button tap-target"
                  >
                    + Registrar Venda
                  </button>
                </div>
              </header>

              {allRiskAlerts.length > 0 && (
                <div
                  style={{
                    background: "#fef2f2",
                    border: "1px solid #fecaca",
                    borderRadius: "12px",
                    padding: "12px 18px",
                    display: "flex",
                    alignItems: "center",
                    gap: "12px",
                    color: "#991b1b",
                    margin: "16px 0",
                    fontSize: "0.95rem",
                  }}
                >
                  <IconAlertTriangle width="22" height="22" />
                  <div>
                    <strong>Atenção Clínica / Contraindicações Identificadas:</strong>{" "}
                    {allRiskAlerts.join(" • ")}
                  </div>
                </div>
              )}

              <div className="tab-group" role="tablist" aria-label="Abas do paciente">
                <button
                  type="button"
                  role="tab"
                  aria-selected={tab === "data"}
                  className="tab-button tap-target"
                  onClick={() => setTab("data")}
                >
                  Dados Cadastrais
                </button>
                <button
                  type="button"
                  role="tab"
                  aria-selected={tab === "history"}
                  className="tab-button tap-target"
                  onClick={() => setTab("history")}
                >
                  Resumo, Privacidade & LGPD
                </button>
                <button
                  type="button"
                  role="tab"
                  aria-selected={tab === "anamnesis"}
                  className="tab-button tap-target"
                  onClick={() => setTab("anamnesis")}
                >
                  Ficha de Anamnese {anamnesisList.length > 0 ? `(${anamnesisList.length})` : ""}
                  {allRiskAlerts.length > 0 && " (com alerta)"}
                </button>
                <button
                  type="button"
                  role="tab"
                  aria-selected={tab === "evaluations"}
                  className="tab-button tap-target"
                  onClick={() => setTab("evaluations")}
                >
                  Avaliações
                </button>
                <button
                  type="button"
                  role="tab"
                  aria-selected={tab === "photos"}
                  className="tab-button tap-target"
                  onClick={() => setTab("photos")}
                >
                  Fotos & Evolução {photosQuery.data && photosQuery.data.length > 0 ? `(${photosQuery.data.length})` : ""}
                </button>
                <button
                  type="button"
                  role="tab"
                  aria-selected={tab === "timeline"}
                  className="tab-button tap-target"
                  onClick={() => setTab("timeline")}
                >
                  Linha do tempo
                </button>
                {vipEnabled && (
                <button
                  type="button"
                  role="tab"
                  aria-selected={tab === "loyalty"}
                  className="tab-button tap-target"
                  onClick={() => setTab("loyalty")}
                >
                  Clube VIP & Fidelidade {patient.loyalty_points ? `(${patient.loyalty_points} pts)` : ""}
                </button>
                )}
              </div>

              <div className="tab-content">
                {tab === "data" && (
                  <div className="card">
                    <PatientForm initial={patient} onSubmit={handleSubmit} submitLabel="Salvar alterações" />
                  </div>
                )}

                {tab === "evaluations" && <EvaluationsTab patientId={patient.id} />}

                {tab === "history" && (
                  <div className="card patient-summary" style={{ display: "flex", flexDirection: "column", gap: "20px" }}>
                    <div className="patient-summary__item">
                      <span className="summary-label">Consentimento LGPD (WhatsApp)</span>
                      <span className="summary-value">
                        {patient.consent_whatsapp ? (
                          <span className="badge badge--success">✓ Autorizado</span>
                        ) : (
                          <span className="badge badge--neutral">Não autorizado</span>
                        )}
                      </span>
                    </div>

                    <div className="patient-summary__item">
                      <span className="summary-label">Data de Nascimento</span>
                      <span className="summary-value">
                        {patient.birth_date ? new Date(patient.birth_date).toLocaleDateString("pt-BR") : "Não informada"}
                      </span>
                    </div>

                    <div className="patient-summary__item">
                      <span className="summary-label">Observações Clínicas</span>
                      <p className="summary-notes">
                        {patient.notes ? patient.notes : "Nenhuma anotação registrada."}
                      </p>
                    </div>

                    <hr style={{ borderColor: "#e7e1d8", margin: "8px 0" }} />

                    <div>
                      <h3 style={{ fontSize: "15px", fontWeight: 700, marginBottom: "8px", color: "#2a2622" }}>
                        Privacidade & Direitos do Titular (LGPD)
                      </h3>
                      <p style={{ fontSize: "13px", color: "#6a6157", marginBottom: "16px" }}>
                        Ações para atender aos direitos de revogação de consentimento, portabilidade e eliminação de dados.
                      </p>

                      <div style={{ display: "flex", flexWrap: "wrap", gap: "10px" }}>
                        <button
                          type="button"
                          onClick={handleExport}
                          disabled={exporting}
                          className="button button--secondary tap-target"
                          style={{ fontSize: "13px" }}
                        >
                          {exporting ? "Exportando..." : "Exportar Dados (JSON)"}
                        </button>

                        {patient.consent_whatsapp && (
                          <button
                            type="button"
                            onClick={handleOptOut}
                            disabled={optOut.isPending}
                            className="button button--secondary tap-target"
                            style={{ fontSize: "13px", color: "#8a5a14" }}
                          >
                            Registrar Opt-Out
                          </button>
                        )}

                        <button
                          type="button"
                          onClick={handleAnonymize}
                          disabled={anonymize.isPending}
                          className="button tap-target"
                          style={{ fontSize: "13px", background: "#b4473c", color: "#fff" }}
                        >
                          Anonimizar Paciente
                        </button>
                      </div>
                    </div>
                  </div>
                )}

                {tab === "anamnesis" && (
                  <div className="card" style={{ display: "flex", flexDirection: "column", gap: "20px" }}>
                    <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", flexWrap: "wrap", gap: "12px" }}>
                      <div>
                        <h3 style={{ margin: 0, fontSize: "1.1rem", fontWeight: 700, color: "var(--text-h)" }}>
                          Histórico de Anamnese & Saúde
                        </h3>
                        <p style={{ margin: "2px 0 0", fontSize: "0.85rem", color: "var(--text-muted)" }}>
                          Fichas respondidas pela paciente com respostas e histórico de saúde
                        </p>
                      </div>
                      <button
                        type="button"
                        className="button button--secondary tap-target"
                        onClick={handleCopyAnamnesis}
                      >
                        {copiedAnamnesis ? <IconCheck width="16" height="16" /> : <IconCopy width="16" height="16" />}
                        <span>{copiedAnamnesis ? "Link Copiado!" : "Copiar Link para Paciente Preencher"}</span>
                      </button>
                    </div>

                    {anamnesisList.length === 0 ? (
                      <div style={{ padding: "40px 20px", textAlign: "center", color: "var(--text-muted)" }}>
                        <p style={{ margin: 0 }}>Nenhuma ficha de anamnese respondida por esta paciente ainda.</p>
                        <p style={{ margin: "6px 0 16px", fontSize: "0.85rem" }}>
                          Copie o link acima e envie pelo WhatsApp para a paciente preencher antes do procedimento.
                        </p>
                        <button
                          type="button"
                          className="button tap-target"
                          onClick={handleCopyAnamnesis}
                        >
                          Copiar Link da Anamnese
                        </button>
                      </div>
                    ) : (
                      <div style={{ display: "flex", flexDirection: "column", gap: "16px" }}>
                        {anamnesisList.map((sub, idx) => (
                          <div
                            key={sub.id}
                            style={{
                              border: "1px solid var(--border)",
                              borderRadius: "12px",
                              padding: "16px",
                              background: "var(--bg-card)",
                            }}
                          >
                            <div style={{ display: "flex", justifyContent: "space-between", alignItems: "flex-start", flexWrap: "wrap", gap: "10px", marginBottom: "12px" }}>
                              <div>
                                <span style={{ fontWeight: 700, fontSize: "0.95rem" }}>
                                  Preenchimento #{anamnesisList.length - idx}
                                </span>
                                <span style={{ marginLeft: "8px", fontSize: "0.85rem", color: "var(--text-muted)" }}>
                                  {sub.submitted_at ? new Date(sub.submitted_at).toLocaleString("pt-BR") : "Pendente"}
                                </span>
                              </div>
                              {sub.has_risk_alerts ? (
                                <span style={{
                                  background: "#fef2f2",
                                  color: "#b4473c",
                                  border: "1px solid #fecaca",
                                  padding: "3px 8px",
                                  borderRadius: "6px",
                                  fontSize: "0.8rem",
                                  fontWeight: 600,
                                  display: "inline-flex",
                                  alignItems: "center",
                                  gap: "4px",
                                }}>
                                  <IconAlertTriangle width="13" height="13" />
                                  {sub.risk_alerts_summary?.length || 1} Alerta(s) Clínico(s)
                                </span>
                              ) : (
                                <span style={{
                                  background: "#eef3ef",
                                  color: "#2e4d3f",
                                  border: "1px solid #cfdcd3",
                                  padding: "3px 8px",
                                  borderRadius: "6px",
                                  fontSize: "0.8rem",
                                  fontWeight: 500,
                                }}>
                                  ✓ Sem Riscos Declarados
                                </span>
                              )}
                            </div>

                            {sub.has_risk_alerts && (
                              <div style={{
                                background: "#fbf6e9",
                                border: "1px solid #f6ecd5",
                                borderRadius: "8px",
                                padding: "10px 14px",
                                marginBottom: "14px",
                                color: "#8a5a14",
                                fontSize: "0.85rem",
                              }}>
                                <strong>Alertas apontados:</strong> {sub.risk_alerts_summary?.join(", ")}
                              </div>
                            )}

                            <div style={{ display: "flex", flexDirection: "column", gap: "8px" }}>
                              {answerRows(sub.answers, templateQuery.data?.questions ?? []).map((row) => (
                                <div key={row.key} style={{ fontSize: "0.88rem", padding: "6px 0", borderBottom: "1px solid var(--border-light, #f3efe9)" }}>
                                  <div style={{ color: "var(--text-muted)", fontSize: "0.8rem" }}>{row.question}</div>
                                  <div style={{ fontWeight: 500, color: "var(--text)" }}>{row.answer}</div>
                                </div>
                              ))}
                            </div>

                            {/* Termo TCLE e Assinatura Digital */}
                            <div
                              style={{
                                marginTop: "14px",
                                paddingTop: "12px",
                                borderTop: "1px dashed var(--border)",
                                display: "flex",
                                flexDirection: "column",
                                gap: "6px",
                              }}
                            >
                              <div style={{ display: "flex", alignItems: "center", gap: "8px", flexWrap: "wrap" }}>
                                {sub.tcle_accepted ? (
                                  <span
                                    style={{
                                      background: "#eef3ef",
                                      color: "#2e4d3f",
                                      border: "1px solid #cfdcd3",
                                      padding: "3px 8px",
                                      borderRadius: "6px",
                                      fontSize: "0.78rem",
                                      fontWeight: 600,
                                    }}
                                  >
                                    TCLE Aceito e Assinado
                                  </span>
                                ) : (
                                  <span
                                    style={{
                                      background: "#f3efe9",
                                      color: "#6a6157",
                                      border: "1px solid #e7e1d8",
                                      padding: "3px 8px",
                                      borderRadius: "6px",
                                      fontSize: "0.78rem",
                                    }}
                                  >
                                    Sem termo formal
                                  </span>
                                )}

                                {sub.signature_name && (
                                  <span style={{ fontSize: "0.82rem", color: "var(--text-muted)" }}>
                                    Declarante: <strong>{sub.signature_name}</strong>
                                  </span>
                                )}
                              </div>

                              {sub.signature_image && (
                                <div style={{ marginTop: "6px" }}>
                                  <span style={{ fontSize: "0.75rem", color: "var(--text-muted)", display: "block", marginBottom: "4px" }}>
                                    Assinatura Digital (manuscrita na tela):
                                  </span>
                                  <div
                                    style={{
                                      background: "#ffffff",
                                      border: "1px solid var(--border)",
                                      borderRadius: "8px",
                                      padding: "6px 12px",
                                      display: "inline-block",
                                      boxShadow: "0 1px 2px rgba(0,0,0,0.04)",
                                    }}
                                  >
                                    <img
                                      src={sub.signature_image}
                                      alt="Assinatura manuscrita da paciente"
                                      style={{ maxHeight: "55px", maxWidth: "220px", display: "block", objectFit: "contain" }}
                                    />
                                  </div>
                                </div>
                              )}

                              {sub.client_ip && (
                                <div style={{ fontSize: "0.72rem", color: "var(--text-muted)", marginTop: "2px" }}>
                                  Carimbo de Auditoria: IP {sub.client_ip} • {sub.tcle_accepted_at ? new Date(sub.tcle_accepted_at).toLocaleString("pt-BR") : ""}
                                </div>
                              )}
                            </div>
                          </div>
                        ))}
                      </div>
                    )}
                  </div>
                )}

                {tab === "photos" && (
                  <PatientPhotosGallery patientId={patient.id} patientName={patient.name} />
                )}

                {tab === "timeline" && <PatientTimelineTab patientId={patient.id} />}

                {tab === "loyalty" && vipEnabled && (
                  <PatientLoyaltyTab
                    patientId={patient.id}
                    patientPhone={patient.phone}
                    patientConsentWhatsapp={patient.consent_whatsapp}
                  />
                )}
              </div>
            </>
          );
        }}
      </AsyncBoundary>
    </div>
  );
}
