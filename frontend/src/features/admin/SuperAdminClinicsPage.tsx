import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import styles from "./SuperAdminClinicsPage.module.css";
import { api } from "@/lib/http/client";
import { useAuth } from "@/lib/auth/AuthContext";
import { startImpersonation } from "@/lib/auth/impersonation";
import { toast } from "@/ui/ToastContext";

interface ClinicUser {
  id: string;
  name: string;
  email: string;
  role: string;
  clinic_id: string | null;
  is_superuser: boolean;
}

const ROLE_LABEL: Record<string, string> = {
  admin: "Administradora",
  professional: "Profissional",
  superadmin: "Super Admin",
};

interface ClinicItem {
  id: string;
  name: string;
  document: string | null;
  phone: string | null;
  email: string | null;
  plan: string;
  is_active: boolean;
  free_pass: boolean;
  users_count: number;
  created_at: string;
}

export function SuperAdminClinicsPage() {
  const navigate = useNavigate();
  const { user: currentUser, checkAuth } = useAuth();
  const [clinics, setClinics] = useState<ClinicItem[]>([]);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [impersonatingId, setImpersonatingId] = useState<string | null>(null);
  const [picker, setPicker] = useState<{ clinic: ClinicItem; users: ClinicUser[] } | null>(null);

  // Modal State
  const [isModalOpen, setIsModalOpen] = useState(false);
  const [editingClinic, setEditingClinic] = useState<ClinicItem | null>(null);
  const [formName, setFormName] = useState("");
  const [formDoc, setFormDoc] = useState("");
  const [formPhone, setFormPhone] = useState("");
  const [formEmail, setFormEmail] = useState("");
  const [formPlan, setFormPlan] = useState("standard");
  const [formFreePass, setFormFreePass] = useState(false);
  const [formSubmitting, setFormSubmitting] = useState(false);
  const [modalError, setModalError] = useState<string | null>(null);

  async function fetchClinics() {
    setIsLoading(true);
    setError(null);
    try {
      const data = await api.get<ClinicItem[]>("/super-admin/clinics");
      setClinics(data);
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Erro ao carregar clínicas.");
    } finally {
      setIsLoading(false);
    }
  }

  useEffect(() => {
    fetchClinics();
  }, []);

  function handleOpenCreate() {
    setEditingClinic(null);
    setFormName("");
    setFormDoc("");
    setFormPhone("");
    setFormEmail("");
    setFormPlan("standard");
    setFormFreePass(false);
    setModalError(null);
    setIsModalOpen(true);
  }

  function handleOpenEdit(clinic: ClinicItem) {
    setEditingClinic(clinic);
    setFormName(clinic.name);
    setFormDoc(clinic.document || "");
    setFormPhone(clinic.phone || "");
    setFormEmail(clinic.email || "");
    setFormPlan(clinic.plan || "standard");
    setFormFreePass(clinic.free_pass);
    setModalError(null);
    setIsModalOpen(true);
  }

  async function handleSaveClinic(e: React.FormEvent) {
    e.preventDefault();
    if (!formName.trim()) {
      setModalError("Nome da clínica é obrigatório.");
      return;
    }

    setFormSubmitting(true);
    setModalError(null);

    const payload = {
      name: formName.trim(),
      document: formDoc.trim() || null,
      phone: formPhone.trim() || null,
      email: formEmail.trim() || null,
      plan: formPlan,
      free_pass: formFreePass,
    };

    try {
      if (editingClinic) {
        await api.put(`/super-admin/clinics/${editingClinic.id}`, payload);
        toast.success("Clínica atualizada com sucesso!");
      } else {
        await api.post("/super-admin/clinics", payload);
        toast.success("Clínica cadastrada com sucesso!");
      }
      setIsModalOpen(false);
      await fetchClinics();
    } catch (err: unknown) {
      setModalError(err instanceof Error ? err.message : "Erro ao salvar clínica.");
    } finally {
      setFormSubmitting(false);
    }
  }

  async function handleToggle(id: string, currentStatus: boolean) {
    try {
      if (currentStatus) {
        await api.del(`/super-admin/clinics/${id}`);
        toast.success("Clínica desativada com sucesso!");
      } else {
        await api.put(`/super-admin/clinics/${id}`, { is_active: true });
        toast.success("Clínica ativada com sucesso!");
      }
      await fetchClinics();
    } catch (err: unknown) {
      toast.error(err instanceof Error ? err.message : "Erro ao alterar status da clínica.");
    }
  }

  /** Entra como um usuário específico da clínica (já escolhido). */
  async function enterAs(clinicUser: { id: string; name: string }, clinic: ClinicItem) {
    if (!currentUser) return;
    setImpersonatingId(clinic.id);
    try {
      await startImpersonation(clinicUser.id, `${clinicUser.name} (${clinic.name})`, currentUser.name, currentUser.id);
      await checkAuth();
      navigate("/dashboard", { replace: true });
    } catch (err: unknown) {
      toast.error(err instanceof Error ? err.message : "Erro ao entrar como clínica.");
      setImpersonatingId(null);
    }
  }

  async function handleImpersonateClinic(clinic: ClinicItem) {
    if (!currentUser) return;
    setImpersonatingId(clinic.id);
    try {
      // Busca o usuário da clínica. Um superadmin só é elegível se for o
      // próprio usuário logado (ele soma a visão de gerente sem perder o
      // privilégio global) — impersonar OUTRO superadmin vazaria acesso a
      // /super-admin/* dentro da sessão de teste, pois o backend não
      // distingue impersonação de login normal (mesmo registro de usuário).
      const allUsers = await api.get<ClinicUser[]>("/super-admin/users");
      const candidates = allUsers.filter(
        (u) => u.clinic_id === clinic.id && (!u.is_superuser || u.id === currentUser.id),
      );
      if (candidates.length === 0) {
        toast.error(`Nenhum usuário encontrado para a clínica "${clinic.name}". Crie um usuário antes de entrar como ela.`);
        setImpersonatingId(null);
        return;
      }
      if (candidates.length > 1) {
        // Duas contas (ex.: administradora e profissional, mesmo nome) têm agendas e pacientes
        // separados. Escolher a primeira em silêncio levava a uma conta sem dados.
        setImpersonatingId(null);
        setPicker({ clinic, users: candidates });
        return;
      }
      await enterAs(candidates[0], clinic);
    } catch (err: unknown) {
      toast.error(err instanceof Error ? err.message : "Erro ao entrar como clínica.");
      setImpersonatingId(null);
    }
  }

  return (
    <div className={styles.container}>
      <header className={styles.header}>
        <div>
          <h1 className={styles.title}>Clínicas (Tenants)</h1>
          <p className={styles.subtitle}>Gerencie as clínicas cadastradas na plataforma SaaS</p>
        </div>
        <button className={styles.btnNew} onClick={handleOpenCreate}>
          <span>+</span> Nova Clínica
        </button>
      </header>

      {error && <div style={{ color: "#b4473c", marginBottom: "16px" }}>{error}</div>}

      <div className={styles.tableCard}>
        {isLoading ? (
          <div style={{ padding: "24px", textAlign: "center", color: "#6a6157" }}>Carregando clínicas...</div>
        ) : clinics.length === 0 ? (
          <div style={{ padding: "24px", textAlign: "center", color: "#6a6157" }}>Nenhuma clínica cadastrada.</div>
        ) : (
          <>
            {/* Tabela para Desktop */}
            <div className={styles.tableWrap}>
              <table className={styles.table}>
                <thead>
                  <tr>
                    <th>Clínica</th>
                    <th>Plano</th>
                    <th>Status</th>
                    <th>Usuários</th>
                    <th>Cadastro</th>
                    <th>Ações</th>
                  </tr>
                </thead>
                <tbody>
                  {clinics.map((c) => (
                    <tr key={c.id}>
                      <td>
                        <div className={styles.clinicName}>{c.name}</div>
                        {c.document && <div className={styles.clinicDoc}>{c.document}</div>}
                      </td>
                      <td>
                        <span style={{ textTransform: "capitalize", fontWeight: 600, fontSize: "13px" }}>
                          {c.plan}
                        </span>
                        {c.free_pass && (
                          <span className={styles.freePassBadge} title="Usa sem pagar: concedido pelo Super Admin">
                            🎟️ Passe livre
                          </span>
                        )}
                      </td>
                      <td>
                        <span className={c.is_active ? styles.statusActive : styles.statusInactive}>
                          {c.is_active ? "● Ativa" : "○ Inativa"}
                        </span>
                      </td>
                      <td>{c.users_count}</td>
                      <td>{new Date(c.created_at).toLocaleDateString("pt-BR")}</td>
                      <td>
                        <div style={{ display: "flex", gap: "8px", flexWrap: "wrap" }}>
                          <button className={styles.btnAction} onClick={() => handleOpenEdit(c)}>
                            Editar
                          </button>
                          <button
                            className={styles.btnAction}
                            onClick={() => handleToggle(c.id, c.is_active)}
                          >
                            {c.is_active ? "Desativar" : "Ativar"}
                          </button>
                          {c.is_active && c.users_count > 0 && (
                            <button
                              className={`${styles.btnAction} ${styles.btnActionImpersonate}`}
                              disabled={impersonatingId === c.id}
                              onClick={() => handleImpersonateClinic(c)}
                              title={`Visualizar sistema como gerente de ${c.name}`}
                            >
                              {impersonatingId === c.id ? "Entrando…" : "👁 Entrar como"}
                            </button>
                          )}
                        </div>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>

            {/* Lista em Cards para Mobile */}
            <div className={styles.mobileCardList}>
              {clinics.map((c) => (
                <div className={styles.clinicCard} key={c.id}>
                  <div className={styles.clinicCardHeader}>
                    <div>
                      <div className={styles.clinicName}>{c.name}</div>
                      {c.document && <div className={styles.clinicDoc}>{c.document}</div>}
                    </div>
                    <span className={c.is_active ? styles.statusActive : styles.statusInactive}>
                      {c.is_active ? "● Ativa" : "○ Inativa"}
                    </span>
                  </div>

                  <div className={styles.clinicCardDetails}>
                    <div className={styles.detailItem}>
                      <span className={styles.detailLabel}>Plano:</span>
                      <span className={styles.planBadge}>{c.plan}</span>
                      {c.free_pass && (
                        <span className={styles.freePassBadge} title="Usa sem pagar: concedido pelo Super Admin">
                          🎟️ Passe livre
                        </span>
                      )}
                    </div>
                    <div className={styles.detailItem}>
                      <span className={styles.detailLabel}>Usuários:</span>
                      <span className={styles.detailValue}>{c.users_count}</span>
                    </div>
                    <div className={styles.detailItem}>
                      <span className={styles.detailLabel}>Cadastro:</span>
                      <span className={styles.detailValue}>
                        {new Date(c.created_at).toLocaleDateString("pt-BR")}
                      </span>
                    </div>
                  </div>

                  <div className={styles.clinicCardActions}>
                    <button className={styles.btnAction} onClick={() => handleOpenEdit(c)}>
                      Editar
                    </button>
                    <button
                      className={styles.btnAction}
                      onClick={() => handleToggle(c.id, c.is_active)}
                    >
                      {c.is_active ? "Desativar" : "Ativar"}
                    </button>
                    {c.is_active && c.users_count > 0 && (
                      <button
                        className={`${styles.btnAction} ${styles.btnActionImpersonate}`}
                        disabled={impersonatingId === c.id}
                        onClick={() => handleImpersonateClinic(c)}
                        title={`Visualizar sistema como gerente de ${c.name}`}
                      >
                        {impersonatingId === c.id ? "Entrando…" : "👁 Entrar como"}
                      </button>
                    )}
                  </div>
                </div>
              ))}
            </div>
          </>
        )}
      </div>

      {picker && (
        <div className={styles.modalOverlay}>
          <div className={styles.modalCard} role="dialog" aria-modal="true" aria-label="Escolher usuária">
            <h2 className={styles.modalTitle}>Entrar como qual usuária?</h2>
            <p style={{ margin: "0 0 12px", fontSize: 13.5, color: "var(--text-muted)" }}>
              A clínica "{picker.clinic.name}" tem {picker.users.length} contas. Cada uma tem a própria agenda e os
              próprios pacientes: escolha a que tem os dados que você quer ver.
            </p>
            <div style={{ display: "flex", flexDirection: "column", gap: 8 }}>
              {picker.users.map((u) => (
                <button
                  key={u.id}
                  type="button"
                  className={styles.btnSubmit}
                  style={{ textAlign: "left", minHeight: 48 }}
                  onClick={() => {
                    const target = picker;
                    setPicker(null);
                    void enterAs(u, target.clinic);
                  }}
                >
                  <strong>{u.name}</strong> · {ROLE_LABEL[u.role] ?? u.role}
                  <br />
                  <span style={{ fontSize: 12.5, opacity: 0.85 }}>{u.email}</span>
                </button>
              ))}
            </div>
            <div className={styles.modalFooter}>
              <button type="button" onClick={() => setPicker(null)} className={styles.btnCancel}>
                Cancelar
              </button>
            </div>
          </div>
        </div>
      )}

      {isModalOpen && (
        <div className={styles.modalOverlay}>
          <div className={styles.modalCard}>
            <h2 className={styles.modalTitle}>
              {editingClinic ? "Editar Clínica" : "Nova Clínica"}
            </h2>

            {modalError && (
              <div className={styles.modalError}>
                {modalError}
              </div>
            )}

            <form onSubmit={handleSaveClinic} className={styles.modalForm}>
              <div className={styles.formGroup}>
                <label className={styles.formLabel}>
                  Nome da Clínica *
                </label>
                <input
                  type="text"
                  required
                  value={formName}
                  onChange={(e) => setFormName(e.target.value)}
                  className={styles.input}
                  placeholder="Ex: Lumière Estética"
                />
              </div>

              <div className={styles.formGroup}>
                <label className={styles.formLabel}>
                  CNPJ / CPF
                </label>
                <input
                  type="text"
                  value={formDoc}
                  onChange={(e) => setFormDoc(e.target.value)}
                  className={styles.input}
                  placeholder="00.000.000/0001-00"
                />
              </div>

              <div className={styles.formGroup}>
                <label className={styles.formLabel}>
                  Telefone / WhatsApp
                </label>
                <input
                  type="text"
                  value={formPhone}
                  onChange={(e) => setFormPhone(e.target.value)}
                  className={styles.input}
                  placeholder="(11) 99999-9999"
                />
              </div>

              <div className={styles.formGroup}>
                <label className={styles.formLabel}>
                  E-mail de Contato
                </label>
                <input
                  type="email"
                  value={formEmail}
                  onChange={(e) => setFormEmail(e.target.value)}
                  className={styles.input}
                  placeholder="contato@clinica.com"
                />
              </div>

              <div className={styles.formGroup}>
                <label className={styles.formLabel}>
                  Plano SaaS
                </label>
                <select
                  value={formPlan}
                  onChange={(e) => setFormPlan(e.target.value)}
                  className={styles.select}
                >
                  <option value="standard">Standard</option>
                  <option value="pro">Pro</option>
                  <option value="enterprise">Enterprise</option>
                </select>
              </div>

              <div className={styles.formGroup}>
                <label className={styles.freePassToggle}>
                  <input
                    type="checkbox"
                    checked={formFreePass}
                    onChange={(e) => setFormFreePass(e.target.checked)}
                  />
                  <span>
                    <strong>Passe livre</strong>
                    <span className={styles.freePassHint}>
                      A clínica usa sem pagar e não vê o aviso de teste vencido.
                    </span>
                  </span>
                </label>
              </div>

              <div className={styles.modalFooter}>
                <button
                  type="button"
                  onClick={() => setIsModalOpen(false)}
                  className={styles.btnCancel}
                >
                  Cancelar
                </button>
                <button
                  type="submit"
                  disabled={formSubmitting}
                  className={styles.btnSubmit}
                >
                  {formSubmitting ? "Salvando..." : "Salvar"}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}
