import { useState, useMemo } from "react";
import { confirmDialog } from "@/ui/confirmDialog";
import { useBirthdays } from "./useBirthdays";
import type { CampaignTemplate } from "./campaignsApi";
import { useCampaignTemplates, useCreateCampaignTemplate, useUpdateCampaignTemplate, useDeleteCampaignTemplate } from "./useCampaignTemplates";
import { useRetentionCards, useReengagement } from "@/features/retention/hooks";
import { Pagination } from "@/ui/Pagination";
import { usePageParam } from "@/lib/hooks/usePageParam";
import { toast } from "@/ui/ToastContext";
import { IconWhatsApp, IconSparkles, IconTarget, IconInfo, IconPlus, IconEdit, IconTrash, IconCopy, IconCheck } from "@/ui/icons";
import { formatBRL } from "@/lib/money/format";
import { add, money, ZERO } from "@/lib/money/money";
import styles from "./WhatsAppCampaignsPage.module.css";
import { BirthdayCard, ReturnOpportunityCard, InactivePatientCard } from "./CampaignCards";
import { TemplateFormModal } from "./TemplateFormModal";
import { DispatchCampaignModal } from "./DispatchCampaignModal";
import { MONTH_NAMES, CAMPAIGN_CATEGORIES, CATEGORY_LABELS, FALLBACK_TEMPLATES } from "./campaignConstants";

const PAGE_SIZE = 12;
const REENGAGEMENT_PAGE_SIZE = 10;

export function WhatsAppCampaignsPage() {
  const currentMonth = new Date().getMonth() + 1;
  const [selectedMonth, setSelectedMonth] = useState<number>(currentMonth);
  const [activeTab, setActiveTab] = useState<"birthdays" | "returns" | "reengagement" | "promos">("birthdays");
  // Página na URL; trocar de aba ou de mês volta para a 1.
  const [page, setPage] = usePageParam(`${activeTab}:${selectedMonth}`);
  const pageSlice = <T,>(items: T[]) => items.slice((page - 1) * PAGE_SIZE, page * PAGE_SIZE);
  const [copiedId, setCopiedId] = useState<string | null>(null);

  // Filtros de Campanhas
  const [campaignCategory, setCampaignCategory] = useState<string>("all");

  // Modais de Campanhas
  const [isTemplateModalOpen, setIsTemplateModalOpen] = useState<boolean>(false);
  const [editingTemplate, setEditingTemplate] = useState<CampaignTemplate | null>(null);
  const [dispatchingTemplate, setDispatchingTemplate] = useState<CampaignTemplate | null>(null);

  // Queries
  const birthdaysQuery = useBirthdays(selectedMonth === 0 ? undefined : selectedMonth);
  const retentionQuery = useRetentionCards();
  const reengagementQuery = useReengagement(
    60,
    activeTab === "reengagement" ? page : 1,
    REENGAGEMENT_PAGE_SIZE,
  );
  const templatesQuery = useCampaignTemplates(campaignCategory === "all" ? undefined : campaignCategory);

  const birthdays = birthdaysQuery.data ?? [];
  const retentionCards = retentionQuery.data ?? [];
  const reengagementData = reengagementQuery.data;
  const templates = templatesQuery.data ?? FALLBACK_TEMPLATES;

  // Mutations
  const createTemplateMutation = useCreateCampaignTemplate();
  const updateTemplateMutation = useUpdateCampaignTemplate();
  const deleteTemplateMutation = useDeleteCampaignTemplate();

  // Cálculos de KPIs
  const totalPotentialReturns = useMemo(() => {
    return retentionCards.reduce(
      (sum, c) => add(sum, money(c.total_potential_value || "0.00")),
      ZERO
    );
  }, [retentionCards]);

  const totalColdPatients = useMemo(() => {
    if (!reengagementData) return 0;
    return (
      (reengagementData.inactive_total_count || 0) +
      (reengagementData.never_treated_total_count || 0)
    );
  }, [reengagementData]);

  const handleCopyText = (id: string, text: string) => {
    navigator.clipboard.writeText(text);
    setCopiedId(id);
    toast.success("Mensagem copiada para a área de transferência!");
    setTimeout(() => setCopiedId(null), 2500);
  };

  const handleOpenCreateModal = () => {
    setEditingTemplate(null);
    setIsTemplateModalOpen(true);
  };

  const handleOpenEditModal = (tpl: CampaignTemplate) => {
    setEditingTemplate(tpl);
    setIsTemplateModalOpen(true);
  };

  const handleDuplicateTemplate = (tpl: CampaignTemplate) => {
    setEditingTemplate({
      ...tpl,
      id: "",
      title: `${tpl.title} (Cópia)`,
      is_system: false,
    });
    setIsTemplateModalOpen(true);
  };

  const handleDeleteTemplate = async (tpl: CampaignTemplate) => {
    if (tpl.is_system) return;
    if (await confirmDialog(`Tem certeza que deseja excluir o modelo "${tpl.title}"?`)) {
      try {
        await deleteTemplateMutation.mutateAsync(tpl.id);
        toast.success("Modelo excluído com sucesso.");
      } catch {
        toast.error("Não foi possível excluir o modelo.");
      }
    }
  };

  return (
    <div className={styles.page}>
      {/* Header Superior */}
      <header className={styles.header}>
        <div className={styles.titleArea}>
          <h1 className={styles.title}>Central de Disparos WhatsApp</h1>
          <p className={styles.subtitle}>
            Aumente o faturamento e a fidelização com mensagens personalizadas em 1 clique para aniversariantes, retornos e reativação.
          </p>
        </div>
      </header>

      {/* Top Metrics Grid */}
      <div className={styles.metricsGrid}>
        <div className={styles.metricCard}>
          <span className={styles.metricLabel}>Aniversariantes do Mês</span>
          <span className={styles.metricValue} style={{ color: "var(--accent)" }}>
            {birthdays.length}
          </span>
          <span className={styles.metricNote}>
            {selectedMonth === 0 ? "Em todo o ano" : `No mês de ${MONTH_NAMES[selectedMonth]}`}
          </span>
        </div>

        <div className={`${styles.metricCard} ${retentionCards.length > 0 ? styles.metricCardAlert : ""}`}>
          <span className={styles.metricLabel}>Retornos a Chamar</span>
          <span className={styles.metricValue} style={{ color: retentionCards.length > 0 ? "#8a5a14" : undefined }}>
            {retentionCards.length}
          </span>
          <span className={styles.metricNote}>
            {formatBRL(totalPotentialReturns)} em receita prevista
          </span>
        </div>

        <div className={styles.metricCard}>
          <span className={styles.metricLabel}>Clientes Inativas</span>
          <span className={styles.metricValue}>{totalColdPatients}</span>
          <span className={styles.metricNote}>Sem procedimentos há mais de 60 dias</span>
        </div>

        <div className={styles.metricCard}>
          <span className={styles.metricLabel}>Modelos de Campanha</span>
          <span className={styles.metricValue}>{templates.length}</span>
          <span className={styles.metricNote}>Padrões e personalizados da clínica</span>
        </div>
      </div>

      {/* Navegação de Abas */}
      <div className={styles.tabGroup}>
        <button
          type="button"
          className={`${styles.tabBtn} ${activeTab === "birthdays" ? styles.tabBtnActive : ""}`}
          onClick={() => setActiveTab("birthdays")}
        >
          🎂 Aniversariantes ({birthdays.length})
        </button>
        <button
          type="button"
          className={`${styles.tabBtn} ${activeTab === "returns" ? styles.tabBtnActive : ""}`}
          onClick={() => setActiveTab("returns")}
        >
          🎯 Retornos Pendentes ({retentionCards.length})
        </button>
        <button
          type="button"
          className={`${styles.tabBtn} ${activeTab === "reengagement" ? styles.tabBtnActive : ""}`}
          onClick={() => setActiveTab("reengagement")}
        >
          💤 Clientes Inativas ({totalColdPatients})
        </button>
        <button
          type="button"
          className={`${styles.tabBtn} ${activeTab === "promos" ? styles.tabBtnActive : ""}`}
          onClick={() => setActiveTab("promos")}
        >
          📢 Campanhas & Promoções ({templates.length})
        </button>
      </div>

      {/* ABA 1: ANIVERSARIANTES */}
      {activeTab === "birthdays" && (
        <section style={{ display: "flex", flexDirection: "column", gap: "16px" }}>
          <div className={styles.toolbar}>
            <div style={{ display: "flex", alignItems: "center", gap: "10px" }}>
              <span style={{ fontSize: "13px", fontWeight: 600, color: "var(--text)" }}>Filtrar por Mês:</span>
              <select
                className={styles.selectInput}
                value={selectedMonth}
                onChange={(e) => setSelectedMonth(Number(e.target.value))}
              >
                {MONTH_NAMES.map((name, idx) => (
                  <option key={idx} value={idx}>
                    {name}
                  </option>
                ))}
              </select>
            </div>
            <span style={{ fontSize: "12.5px", color: "var(--text-muted)" }}>
              {birthdays.length} {birthdays.length === 1 ? "paciente encontrada" : "pacientes encontradas"}
            </span>
          </div>

          {birthdays.length === 0 ? (
            <div className={styles.emptyState}>
              <IconSparkles width="36" height="36" color="var(--accent)" />
              <h3 className={styles.emptyTitle}>Nenhum aniversariante neste mês</h3>
              <p className={styles.emptyDesc}>
                Conforme você cadastrar as datas de nascimento no prontuário das clientes, elas aparecerão aqui automaticamente para envio de parabéns e mimos.
              </p>
            </div>
          ) : (
            <div className={styles.cardsGrid}>
              {pageSlice(birthdays).map((item) => (
                <BirthdayCard key={item.patient_id} item={item} />
              ))}
            </div>
          )}
          {birthdays.length > 0 && (
            <Pagination page={page} pageSize={PAGE_SIZE} totalCount={birthdays.length} onPageChange={setPage}
              noun={["aniversariante", "aniversariantes"]} ariaLabel="Páginas de aniversariantes" />
          )}
        </section>
      )}

      {/* ABA 2: RETORNOS PENDENTES */}
      {activeTab === "returns" && (
        <section style={{ display: "flex", flexDirection: "column", gap: "16px" }}>
          {retentionCards.length === 0 ? (
            <div className={styles.emptyState}>
              <IconTarget width="36" height="36" color="var(--accent)" />
              <h3 className={styles.emptyTitle}>Todos os retornos em dia! 🎉</h3>
              <p className={styles.emptyDesc}>
                Não há pacientes na janela de retoque ou manutenção pendentes no momento.
              </p>
            </div>
          ) : (
            <div className={styles.cardsGrid}>
              {pageSlice(retentionCards).map((card) => (
                <ReturnOpportunityCard key={card.patient_id} card={card} />
              ))}
            </div>
          )}
          {retentionCards.length > 0 && (
            <Pagination page={page} pageSize={PAGE_SIZE} totalCount={retentionCards.length} onPageChange={setPage}
              noun={["paciente", "pacientes"]} ariaLabel="Páginas de retornos pendentes" />
          )}
        </section>
      )}

      {/* ABA 3: REATIVAÇÃO DE INATIVAS */}
      {activeTab === "reengagement" && (
        <section style={{ display: "flex", flexDirection: "column", gap: "16px" }}>
          {totalColdPatients === 0 ? (
            <div className={styles.emptyState}>
              <h3 className={styles.emptyTitle}>Nenhuma cliente inativa no momento</h3>
              <p className={styles.emptyDesc}>
                Sua base está engajada e ativa com atendimentos recentes!
              </p>
            </div>
          ) : (
            <div className={styles.cardsGrid}>
              {reengagementData?.inactive.map((patient) => (
                <InactivePatientCard key={patient.patient_id} patient={patient} />
              ))}
              {reengagementData?.never_treated.map((patient) => (
                <InactivePatientCard key={patient.patient_id} patient={patient} isNeverTreated />
              ))}
            </div>
          )}
          {totalColdPatients > 0 && reengagementData && (
            <Pagination
              page={page}
              pageSize={REENGAGEMENT_PAGE_SIZE}
              totalCount={Math.max(reengagementData.inactive_total_count, reengagementData.never_treated_total_count)}
              onPageChange={setPage}
              showTotal={false}
              noun={["paciente", "pacientes"]}
              ariaLabel="Páginas de clientes inativas"
            />
          )}
        </section>
      )}

      {/* ABA 4: CAMPANHAS & PROMOÇÕES */}
      {activeTab === "promos" && (
        <section style={{ display: "flex", flexDirection: "column", gap: "18px" }}>
          <div className={styles.campaignsTopBar}>
            <div className={styles.categoryFilterGroup}>
              {CAMPAIGN_CATEGORIES.map((cat) => (
                <button
                  key={cat.id}
                  type="button"
                  className={`${styles.filterChip} ${
                    campaignCategory === cat.id ? styles.filterChipActive : ""
                  }`}
                  onClick={() => setCampaignCategory(cat.id)}
                >
                  {cat.label}
                </button>
              ))}
            </div>

            <button
              type="button"
              className={styles.newCampaignBtn}
              onClick={handleOpenCreateModal}
            >
              <IconPlus width="16" height="16" />
              <span>Novo Modelo de Campanha</span>
            </button>
          </div>

          <div style={{ background: "rgba(74, 107, 87, 0.08)", padding: "12px 16px", borderRadius: "10px", fontSize: "13px", color: "var(--text)" }}>
            <IconInfo width="14" height="14" style={{ verticalAlign: "-2px", marginRight: "6px", color: "var(--accent)" }} />
            Modelos de copywriting com gatilhos mentais para estética. Você pode personalizar o texto, criar novos modelos exclusivos para sua clínica ou disparar diretamente para qualquer paciente cadastrada no WhatsApp.
          </div>

          {templates.length === 0 ? (
            <div className={styles.emptyState}>
              <IconSparkles width="36" height="36" color="var(--accent)" />
              <h3 className={styles.emptyTitle}>Nenhum modelo encontrado nesta categoria</h3>
              <p className={styles.emptyDesc}>
                Crie um modelo customizado para suas campanhas e ofertas promocionais.
              </p>
              <button
                type="button"
                className={styles.newCampaignBtn}
                style={{ marginTop: "10px" }}
                onClick={handleOpenCreateModal}
              >
                <IconPlus width="16" height="16" />
                <span>Criar Primeiro Modelo</span>
              </button>
            </div>
          ) : (
            <div className={styles.cardsGrid}>
              {templates.map((tpl) => (
                <div key={tpl.id} className={styles.promoCard}>
                  <div className={styles.promoCardTop}>
                    <div style={{ flex: 1, minWidth: 0 }}>
                      <div className={styles.promoBadgesRow}>
                        <span className={styles.tagBadge}>
                          {CATEGORY_LABELS[tpl.category] || tpl.category}
                        </span>
                        <span
                          className={`${styles.tagBadge} ${
                            tpl.is_system ? styles.badgeSystem : styles.badgeCustom
                          }`}
                        >
                          {tpl.is_system ? "Modelo Padrão" : "Personalizado"}
                        </span>
                      </div>
                      <h3 className={styles.promoTitle}>{tpl.title}</h3>
                    </div>

                    <div className={styles.promoActionsRow}>
                      <button
                        type="button"
                        className={styles.iconBtn}
                        title="Duplicar como novo modelo"
                        onClick={() => handleDuplicateTemplate(tpl)}
                      >
                        <IconCopy width="15" height="15" />
                      </button>
                      {!tpl.is_system && (
                        <>
                          <button
                            type="button"
                            className={styles.iconBtn}
                            title="Editar modelo"
                            onClick={() => handleOpenEditModal(tpl)}
                          >
                            <IconEdit width="15" height="15" />
                          </button>
                          <button
                            type="button"
                            className={`${styles.iconBtn} ${styles.iconBtnDanger}`}
                            title="Excluir modelo"
                            onClick={() => handleDeleteTemplate(tpl)}
                          >
                            <IconTrash width="15" height="15" />
                          </button>
                        </>
                      )}
                    </div>
                  </div>

                  {tpl.description && (
                    <p className={styles.promoText}>{tpl.description}</p>
                  )}

                  <div className={styles.messagePreview} style={{ fontStyle: "italic" }}>
                    "{tpl.message_text}"
                  </div>

                  <div className={styles.promoCardFooter}>
                    <button
                      type="button"
                      className={styles.wppButton}
                      style={{
                        background: copiedId === tpl.id ? "#3b5846" : undefined,
                        flex: 1,
                      }}
                      onClick={() => handleCopyText(tpl.id, tpl.message_text)}
                    >
                      {copiedId === tpl.id ? (
                        <>
                          <IconCheck width="15" height="15" />
                          <span>Copiado! ✨</span>
                        </>
                      ) : (
                        <>
                          <IconCopy width="15" height="15" />
                          <span>Copiar Mensagem</span>
                        </>
                      )}
                    </button>

                    <button
                      type="button"
                      className={styles.secondaryCardBtn}
                      title="Disparar esta campanha para uma paciente selecionada"
                      onClick={() => setDispatchingTemplate(tpl)}
                    >
                      <IconWhatsApp width="15" height="15" style={{ color: "#25d366" }} />
                      <span>Disparar para Paciente</span>
                    </button>
                  </div>
                </div>
              ))}
            </div>
          )}
        </section>
      )}

      {/* MODAL 1: CRIAR / EDITAR MODELO DE CAMPANHA */}
      {isTemplateModalOpen && (
        <TemplateFormModal
          template={editingTemplate}
          isOpen={isTemplateModalOpen}
          onClose={() => {
            setIsTemplateModalOpen(false);
            setEditingTemplate(null);
          }}
          onSave={async (formData) => {
            try {
              if (editingTemplate && editingTemplate.id) {
                await updateTemplateMutation.mutateAsync({
                  id: editingTemplate.id,
                  data: formData,
                });
                toast.success("Modelo atualizado com sucesso!");
              } else {
                await createTemplateMutation.mutateAsync(formData);
                toast.success("Modelo de campanha salvo com sucesso!");
              }
              setIsTemplateModalOpen(false);
              setEditingTemplate(null);
            } catch {
              toast.error("Erro ao salvar o modelo de campanha.");
            }
          }}
          isSaving={createTemplateMutation.isPending || updateTemplateMutation.isPending}
        />
      )}

      {/* MODAL 2: DISPARAR CAMPANHA PARA PACIENTE */}
      {dispatchingTemplate && (
        <DispatchCampaignModal
          template={dispatchingTemplate}
          onClose={() => setDispatchingTemplate(null)}
        />
      )}
    </div>
  );
}
