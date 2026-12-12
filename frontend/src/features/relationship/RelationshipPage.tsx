import { useMemo, useState } from "react";
import { useSearchParams } from "react-router-dom";
import { confirmDialog } from "@/ui/confirmDialog";
import { AsyncBoundary } from "@/ui/AsyncBoundary";
import { EmptyState } from "@/ui/EmptyState";
import { Pagination } from "@/ui/Pagination";
import { usePageParam } from "@/lib/hooks/usePageParam";
import { toast } from "@/ui/ToastContext";
import { IconWhatsApp, IconSparkles, IconInfo, IconPlus, IconEdit, IconTrash, IconCopy, IconCheck } from "@/ui/icons";
import { formatBRL } from "@/lib/money/format";
import { add, cmp, money, ZERO } from "@/lib/money/money";
import { useRetentionCards, useReengagement } from "@/features/retention/hooks";
import { RetentionCard } from "@/features/retention/RetentionCard";
import { ReengagementSection } from "@/features/retention/ReengagementSection";
import { OpenPackagesList } from "@/features/agenda/OpenPackagesList";
import { useOpenPackages } from "@/features/agenda/hooks";
import { useBirthdays } from "@/features/whatsapp-campaigns/useBirthdays";
import type { CampaignTemplate } from "@/features/whatsapp-campaigns/campaignsApi";
import {
  useCampaignTemplates,
  useCreateCampaignTemplate,
  useUpdateCampaignTemplate,
  useDeleteCampaignTemplate,
} from "@/features/whatsapp-campaigns/useCampaignTemplates";
import { BirthdayCard } from "@/features/whatsapp-campaigns/CampaignCards";
import { TemplateFormModal } from "@/features/whatsapp-campaigns/TemplateFormModal";
import { DispatchCampaignModal } from "@/features/whatsapp-campaigns/DispatchCampaignModal";
import {
  MONTH_NAMES,
  CAMPAIGN_CATEGORIES,
  CATEGORY_LABELS,
  FALLBACK_TEMPLATES,
} from "@/features/whatsapp-campaigns/campaignConstants";
import styles from "@/features/whatsapp-campaigns/WhatsAppCampaignsPage.module.css";
import { QUEUES, parseQueue } from "./queues";

const PAGE_SIZE = 10;

/**
 * RR-01: uma tela só para "quem devo chamar", em filas. Une "Quem chamar hoje?" e a Central de
 * Disparos, que mostravam os mesmos retornos e as mesmas inativas em cartões diferentes. Ficam os
 * cartões de retorno e reengajamento da primeira (respeitam o consentimento de WhatsApp, registram o
 * contato e sugerem a mensagem); os da Central, que não faziam nada disso, saíram.
 */
export function RelationshipPage() {
  const [searchParams, setSearchParams] = useSearchParams();
  const activeTab = parseQueue(searchParams.get("fila"));
  function selectQueue(id: (typeof QUEUES)[number]["id"]) {
    const next = new URLSearchParams(searchParams);
    next.set("fila", id);
    next.delete("page");
    setSearchParams(next, { replace: true });
  }

  const currentMonth = new Date().getMonth() + 1;
  const [selectedMonth, setSelectedMonth] = useState<number>(currentMonth);
  const [page, setPage] = usePageParam(`${activeTab}:${selectedMonth}`);
  const pageSlice = <T,>(items: T[]) => items.slice((page - 1) * PAGE_SIZE, page * PAGE_SIZE);
  const [copiedId, setCopiedId] = useState<string | null>(null);

  // Filtros de modelos
  const [campaignCategory, setCampaignCategory] = useState<string>("all");

  // Modais de modelos
  const [isTemplateModalOpen, setIsTemplateModalOpen] = useState<boolean>(false);
  const [editingTemplate, setEditingTemplate] = useState<CampaignTemplate | null>(null);
  const [dispatchingTemplate, setDispatchingTemplate] = useState<CampaignTemplate | null>(null);

  // Queries (as contagens das abas vêm de todas, para o número aparecer sem abrir a fila)
  const retentionQuery = useRetentionCards();
  const birthdaysQuery = useBirthdays(selectedMonth === 0 ? undefined : selectedMonth);
  const coldCountQuery = useReengagement(60, 1, 1);
  const packagesQuery = useOpenPackages();
  const templatesQuery = useCampaignTemplates(campaignCategory === "all" ? undefined : campaignCategory);

  const retentionCards = retentionQuery.data;
  const birthdays = birthdaysQuery.data ?? [];
  const templates = templatesQuery.data ?? FALLBACK_TEMPLATES;
  const coldCount = coldCountQuery.data
    ? coldCountQuery.data.inactive_total_count + coldCountQuery.data.never_treated_total_count
    : null;
  const packagesCount = packagesQuery.data ? packagesQuery.data.filter((p) => p.pending_sessions > 0).length : null;

  const counts: Record<(typeof QUEUES)[number]["id"], number | null> = {
    retorno: retentionCards?.length ?? null,
    aniversarios: birthdaysQuery.data ? birthdays.length : null,
    inativas: coldCount,
    pacotes: packagesCount,
    modelos: templates.length,
  };

  // Mutations
  const createTemplateMutation = useCreateCampaignTemplate();
  const updateTemplateMutation = useUpdateCampaignTemplate();
  const deleteTemplateMutation = useDeleteCampaignTemplate();

  // I7: valor de retorno é previsão, não receita.
  const totalPotentialReturns = useMemo(
    () => (retentionCards ?? []).reduce((sum, c) => add(sum, money(c.total_potential_value || "0.00")), ZERO),
    [retentionCards],
  );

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
      <header className={styles.header}>
        <div className={styles.titleArea}>
          <h1 className={styles.title}>Relacionamento</h1>
          <p className={styles.subtitle}>
            Quem devo chamar hoje? Retornos, aniversários, clientes paradas e pacotes sem horário, em filas.
          </p>
        </div>
      </header>

      <div className={styles.tabGroup} role="tablist" aria-label="Filas de relacionamento">
        {QUEUES.map((queue) => (
          <button
            key={queue.id}
            type="button"
            role="tab"
            aria-selected={activeTab === queue.id}
            className={`${styles.tabBtn} ${activeTab === queue.id ? styles.tabBtnActive : ""}`}
            onClick={() => selectQueue(queue.id)}
          >
            {queue.emoji} {queue.label}
            {counts[queue.id] !== null ? ` (${counts[queue.id]})` : ""}
          </button>
        ))}
      </div>

      {/* FILA: RETORNO */}
      {activeTab === "retorno" && (
        <section style={{ display: "flex", flexDirection: "column", gap: "16px" }}>
          <p className="page__subtitle" style={{ margin: 0 }}>
            Clientes na janela de retorno, da maior receita prevista para a menor.
            {retentionCards && retentionCards.length > 0 && (
              <> Receita prevista (estimada): <strong>{formatBRL(totalPotentialReturns)}</strong>.</>
            )}
          </p>
          <AsyncBoundary
            query={retentionQuery}
            skeleton={<p>Buscando oportunidades de retorno…</p>}
            empty={
              <EmptyState
                tone="good"
                title="Ninguém para chamar hoje!"
                body="Todos os retornos estão em dia ou as clientes já têm agendamentos futuros."
              />
            }
            isEmpty={(cards) => cards.length === 0}
          >
            {(cards) => {
              // F-015a: ordenação por valor potencial decrescente, com o comparador puro cmp.
              const sorted = cards
                .slice()
                .sort((a, b) => cmp(money(b.total_potential_value), money(a.total_potential_value)));
              return (
                <>
                  <div className="retention-list">
                    {pageSlice(sorted).map((card) => (
                      <RetentionCard key={card.patient_id} card={card} />
                    ))}
                  </div>
                  <Pagination
                    page={page}
                    pageSize={PAGE_SIZE}
                    totalCount={sorted.length}
                    onPageChange={setPage}
                    noun={["cliente", "clientes"]}
                    ariaLabel="Páginas de retornos"
                  />
                </>
              );
            }}
          </AsyncBoundary>
        </section>
      )}

      {/* FILA: ANIVERSÁRIOS */}
      {activeTab === "aniversarios" && (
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

      {/* FILA: CLIENTES PARADAS */}
      {activeTab === "inativas" && <ReengagementSection />}

      {/* FILA: PACOTES PARADOS */}
      {activeTab === "pacotes" && <OpenPackagesList />}

      {/* FILA: MODELOS DE MENSAGEM */}
      {activeTab === "modelos" && (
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
