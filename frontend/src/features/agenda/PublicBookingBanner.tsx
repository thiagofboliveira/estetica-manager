import { useRef, useState } from "react";
import { useAuth } from "@/lib/auth/AuthContext";
import { PublicPageChecklist } from "./PublicPageChecklist";
import { compressImage } from "@/features/patients/imageUtils";
import { toast } from "@/ui/ToastContext";
import { normalizeInstagramHandle } from "@/features/public-booking/profileLinks";
import styles from "./PublicBookingBanner.module.css";
import { IconCalendar } from "@/ui/icons";

export function PublicBookingBanner() {
  const { user, updatePublicProfile } = useAuth();
  const [copied, setCopied] = useState(false);
  const [showModal, setShowModal] = useState(false);

  const [slugInput, setSlugInput] = useState(user?.slug || "");
  const [bioInput, setBioInput] = useState(user?.bio || "");
  const [avatarUrlInput, setAvatarUrlInput] = useState(user?.avatar_url || "");
  const [avatarProcessing, setAvatarProcessing] = useState(false);
  const avatarFileRef = useRef<HTMLInputElement>(null);
  const [specialtyInput, setSpecialtyInput] = useState(user?.specialty || "");
  const [sinceInput, setSinceInput] = useState(user?.practicing_since?.toString() || "");
  const [credentialsInput, setCredentialsInput] = useState(user?.credentials || "");
  const [areaInput, setAreaInput] = useState(user?.service_area || "");
  const [reviewsInput, setReviewsInput] = useState(user?.reviews_url || "");
  const [instagramInput, setInstagramInput] = useState(user?.instagram_handle || "");
  const [addressInput, setAddressInput] = useState(user?.address || "");
  const [policyInput, setPolicyInput] = useState(user?.cancellation_policy || "");
  const [paymentInput, setPaymentInput] = useState(user?.payment_methods || "");
  const [phoneInput, setPhoneInput] = useState(user?.phone || "");
  const [saving, setSaving] = useState(false);
  const [modalError, setModalError] = useState<string | null>(null);

  if (!user || user.role === "receptionist") return null;

  // Sem slug não existe página pública (ex.: conta da plataforma). Mostrar um
  // link inventado ("minha-agenda") levava a uma página "não encontrada".
  const currentSlug = user.slug || null;
  const isPlatformAccount = user.role === "superadmin";
  const publicUrl = currentSlug ? `${window.location.origin}/agendar/${currentSlug}` : null;

  // A foto vira um quadrado de 256px no próprio navegador (~15 KB): vai no perfil
  // sem precisar de link nem de serviço de arquivos.
  const handleAvatarFile = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    e.target.value = ""; // permite escolher o mesmo arquivo de novo
    if (!file) return;
    if (!file.type.startsWith("image/")) {
      toast.show("Escolha um arquivo de imagem (JPG, PNG ou WebP).", "error");
      return;
    }
    setAvatarProcessing(true);
    try {
      setAvatarUrlInput(await compressImage(file, 256, 0.85, true));
    } catch {
      toast.show("Não consegui ler essa imagem. Tente outra foto.", "error");
    } finally {
      setAvatarProcessing(false);
    }
  };

  // Recarrega o formulário com o que está salvo (descarta edição cancelada).
  const openEditor = () => {
    const suggested = (user.name || "")
      .toLowerCase()
      .normalize("NFD")
      .replace(/[\u0300-\u036f]/g, "")
      .replace(/[^a-z0-9]+/g, "-")
      .replace(/^-|-$/g, "");
    setSlugInput(user.slug || suggested);
    setBioInput(user.bio || "");
    setAvatarUrlInput(user.avatar_url || "");
    setSpecialtyInput(user.specialty || "");
    setSinceInput(user.practicing_since?.toString() || "");
    setCredentialsInput(user.credentials || "");
    setAreaInput(user.service_area || "");
    setReviewsInput(user.reviews_url || "");
    setInstagramInput(user.instagram_handle || "");
    setAddressInput(user.address || "");
    setPolicyInput(user.cancellation_policy || "");
    setPaymentInput(user.payment_methods || "");
    setPhoneInput(user.phone || "");
    setShowModal(true);
  };

  const handleCopy = () => {
    if (!publicUrl) return;
    navigator.clipboard.writeText(publicUrl);
    setCopied(true);
    setTimeout(() => setCopied(false), 2500);
  };

  const handleSaveProfile = async (e: React.FormEvent) => {
    e.preventDefault();
    setSaving(true);
    setModalError(null);

    try {
      const cleanSlug = slugInput
        .trim()
        .toLowerCase()
        .replace(/[^a-z0-9-]/g, "-")
        .replace(/-+/g, "-")
        .replace(/^-|-$/g, "");

      if (cleanSlug.length < 3) {
        setModalError("O link deve ter pelo menos 3 caracteres alfanuméricos.");
        setSaving(false);
        return;
      }

      const since = sinceInput.trim();
      const thisYear = new Date().getFullYear();
      if (since && !(/^\d{4}$/.test(since) && +since >= 1950 && +since <= thisYear)) {
        setModalError(`Informe o ano em que começou a atuar (entre 1950 e ${thisYear}).`);
        setSaving(false);
        return;
      }
      const reviews = reviewsInput.trim();
      if (reviews && !reviews.startsWith("https://")) {
        setModalError("O link das avaliações precisa começar com https://");
        setSaving(false);
        return;
      }

      const instagramRaw = instagramInput.trim();
      const instagram = normalizeInstagramHandle(instagramRaw);
      if (instagramRaw && !instagram) {
        setModalError("Instagram inválido: use só letras, números, ponto e underscore (até 30).");
        setSaving(false);
        return;
      }

      await updatePublicProfile({
        slug: cleanSlug,
        bio: bioInput.trim() || undefined,
        // "" apaga a foto; ausente não mexe.
        avatar_url: avatarUrlInput.trim(),
        specialty: specialtyInput.trim() || undefined,
        // Portfólio: vazio apaga a seção da página pública.
        practicing_since: since ? +since : null,
        credentials: credentialsInput.trim(),
        service_area: areaInput.trim(),
        reviews_url: reviews,
        instagram_handle: instagram ?? "",
        address: addressInput.trim(),
        cancellation_policy: policyInput.trim(),
        payment_methods: paymentInput.trim(),
        phone: phoneInput.trim(),
      });
      setShowModal(false);
    } catch (err: unknown) {
      const error = err as Error;
      setModalError(error.message || "Erro ao salvar perfil público.");
    } finally {
      setSaving(false);
    }
  };

  return (
    <>
      <div className={styles.banner}>
        <div className={styles.info}>
          <div className={styles.icon}><IconCalendar width="20" height="20" /></div>
          <div className={styles.textGroup}>
            <span className={styles.title}>Seu Link de Agendamento (Bio & WhatsApp)</span>
            {publicUrl ? (
              <span className={styles.linkPreview}>{publicUrl}</span>
            ) : (
              <span className={styles.linkPreview}>
                {isPlatformAccount
                  ? "A conta da plataforma não tem página de agendamento."
                  : "Você ainda não tem um link. Toque em \"Criar meu link\" para escolher o endereço."}
              </span>
            )}
          </div>
        </div>

        <div className={styles.actions}>
          {currentSlug ? (
            <>
              <button type="button" className={styles.btnCopy} onClick={handleCopy}>
                {copied ? "✓ Link Copiado!" : "Copiar Link da Bio"}
              </button>

              <a
                href={`/agendar/${currentSlug}`}
                target="_blank"
                rel="noopener noreferrer"
                className={styles.btnSecondary}
              >
                Visualizar Página ↗
              </a>

              <button
                type="button"
                className={styles.btnSecondary}
                onClick={openEditor}
              >
                Personalizar
              </button>
            </>
          ) : isPlatformAccount ? null : (
            <button type="button" className={styles.btnCopy} onClick={openEditor}>
              Criar meu link
            </button>
          )}
        </div>
      </div>

      <PublicPageChecklist slug={user.slug} fields={user} onEdit={openEditor} />

      {showModal && (
        <div className={styles.modalBackdrop}>
          <form className={styles.modalContent} onSubmit={handleSaveProfile}>
            <h2 className={styles.modalTitle}>Personalizar Perfil & Link de Agendamento</h2>
            <p className={styles.modalDescription}>
              Personalize como sua clínica ou consultório aparece para os pacientes no link da bio e WhatsApp.
            </p>

            <div className={styles.inputGroup}>
              <label className={styles.label}>Foto de Perfil ou Logotipo da Clínica</label>
              <div style={{ display: "flex", gap: "12px", alignItems: "center" }}>
                {avatarUrlInput.trim() ? (
                  <img
                    src={avatarUrlInput.trim()}
                    alt="Preview avatar"
                    style={{
                      width: "48px",
                      height: "48px",
                      borderRadius: "50%",
                      objectFit: "cover",
                      border: "2px solid #b7791f",
                      flexShrink: 0,
                    }}
                  />
                ) : (
                  <div
                    style={{
                      width: "48px",
                      height: "48px",
                      borderRadius: "50%",
                      background: "linear-gradient(135deg, #f6ecd5, #ecdcae)",
                      color: "#8a5a14",
                      display: "flex",
                      alignItems: "center",
                      justifyContent: "center",
                      fontSize: "18px",
                      fontWeight: "bold",
                      flexShrink: 0,
                    }}
                  >
                    {user.name.charAt(0).toUpperCase()}
                  </div>
                )}
                <div style={{ display: "flex", gap: "8px", flexWrap: "wrap", flex: 1 }}>
                  <input
                    ref={avatarFileRef}
                    type="file"
                    accept="image/*"
                    hidden
                    onChange={handleAvatarFile}
                  />
                  <button
                    type="button"
                    className="button button--secondary tap-target"
                    onClick={() => avatarFileRef.current?.click()}
                    disabled={avatarProcessing}
                  >
                    {avatarProcessing
                      ? "Preparando foto…"
                      : avatarUrlInput.trim()
                        ? "Trocar foto"
                        : "Escolher foto do celular ou computador"}
                  </button>
                  {avatarUrlInput.trim() && (
                    <button
                      type="button"
                      className="button button--ghost tap-target"
                      onClick={() => setAvatarUrlInput("")}
                    >
                      Remover
                    </button>
                  )}
                </div>
              </div>
            </div>

            <div className={styles.inputGroup}>
              <label className={styles.label}>Especialidade / Título Profissional</label>
              <input
                type="text"
                className={styles.input}
                placeholder="Ex: Biomédica Esteta • Harmonização Facial"
                value={specialtyInput}
                onChange={(e) => setSpecialtyInput(e.target.value)}
              />
            </div>

            <div className={styles.inputGroup}>
              <label className={styles.label}>Link Personalizado (slug)</label>
              <div style={{ display: "flex", alignItems: "center", gap: "6px" }}>
                <span style={{ fontSize: "0.85rem", color: "var(--text-muted)" }}>
                  /agendar/
                </span>
                <input
                  type="text"
                  className={styles.input}
                  style={{ flex: 1 }}
                  placeholder="dra-camila"
                  value={slugInput}
                  onChange={(e) => setSlugInput(e.target.value)}
                  required
                />
              </div>
            </div>

            <div className={styles.inputGroup}>
              <label className={styles.label}>Bio / Apresentação (opcional)</label>
              <textarea
                className={styles.input}
                rows={3}
                placeholder="Ex: Consultório especializado em rejuvenescimento natural, estética facial e cuidados com a pele."
                value={bioInput}
                onChange={(e) => setBioInput(e.target.value)}
              />
            </div>

            <h3 className={styles.sectionLabel}>Sobre você (portfólio)</h3>
            <p className={styles.hint}>
              Aparece no mesmo link, acima da agenda. Responde &quot;quem é você?&quot; antes de a paciente marcar.
              Deixe em branco o que não quiser mostrar.
            </p>

            <div className={styles.inputGroup}>
              <label className={styles.label} htmlFor="pf-since">Atua desde (ano)</label>
              <input
                id="pf-since"
                type="text"
                inputMode="numeric"
                maxLength={4}
                className={styles.input}
                placeholder="Ex: 2016"
                value={sinceInput}
                onChange={(e) => setSinceInput(e.target.value.replace(/\D/g, ""))}
              />
            </div>

            <div className={styles.inputGroup}>
              <label className={styles.label} htmlFor="pf-credentials">Formação e certificados</label>
              <textarea
                id="pf-credentials"
                className={styles.input}
                rows={4}
                maxLength={1500}
                placeholder={"Um por linha. Ex:\nBiomedicina — UNIP\nPós em Estética Avançada"}
                value={credentialsInput}
                onChange={(e) => setCredentialsInput(e.target.value)}
              />
            </div>

            <div className={styles.inputGroup}>
              <label className={styles.label} htmlFor="pf-area">Onde atende</label>
              <input
                id="pf-area"
                type="text"
                maxLength={160}
                className={styles.input}
                placeholder="Ex: Moema, São Paulo"
                value={areaInput}
                onChange={(e) => setAreaInput(e.target.value)}
              />
            </div>

            <div className={styles.inputGroup}>
              <label className={styles.label} htmlFor="pf-reviews">Link das suas avaliações no Google</label>
              <input
                id="pf-reviews"
                type="url"
                className={styles.input}
                placeholder="https://g.page/r/..."
                value={reviewsInput}
                onChange={(e) => setReviewsInput(e.target.value)}
              />
              <p className={styles.hint}>
                No Google Meu Negócio: &quot;Pedir avaliações&quot; → copiar o link.
              </p>
            </div>

            <div className={styles.inputGroup}>
              <label className={styles.label} htmlFor="pf-instagram">Instagram</label>
              <input
                id="pf-instagram"
                type="text"
                maxLength={31}
                className={styles.input}
                placeholder="@seuusuario"
                value={instagramInput}
                onChange={(e) => setInstagramInput(e.target.value)}
              />
            </div>

            <div className={styles.inputGroup}>
              <label className={styles.label} htmlFor="pf-address">Endereço</label>
              <input
                id="pf-address"
                type="text"
                maxLength={200}
                className={styles.input}
                placeholder="Rua, número, bairro, cidade"
                value={addressInput}
                onChange={(e) => setAddressInput(e.target.value)}
              />
              <p className={styles.hint}>
                A paciente vê o mapa e o botão &quot;Como chegar&quot; com este endereço.
              </p>
            </div>

            <div className={styles.inputGroup}>
              <label className={styles.label} htmlFor="pf-policy">Política de cancelamento</label>
              <textarea
                id="pf-policy"
                className={styles.input}
                rows={3}
                maxLength={600}
                placeholder="Ex: Remarcações e cancelamentos com até 24 horas de antecedência. Atrasos acima de 15 minutos podem reduzir o tempo do atendimento."
                value={policyInput}
                onChange={(e) => setPolicyInput(e.target.value)}
              />
              <p className={styles.hint}>
                A paciente lê antes de confirmar e também no link para remarcar ou cancelar.
              </p>
            </div>

            <h3 className={styles.sectionLabel}>Para o chat do seu link</h3>
            <p className={styles.hint}>
              O chat da página responde com isto e, quando a paciente pede, leva a conversa para o seu WhatsApp.
            </p>

            <div className={styles.inputGroup}>
              <label className={styles.label} htmlFor="pf-phone">WhatsApp para as pacientes</label>
              <input
                id="pf-phone"
                type="tel"
                inputMode="tel"
                maxLength={25}
                className={styles.input}
                placeholder="(31) 98765-4321"
                value={phoneInput}
                onChange={(e) => setPhoneInput(e.target.value)}
              />
            </div>

            <div className={styles.inputGroup}>
              <label className={styles.label} htmlFor="pf-payment">Formas de pagamento</label>
              <input
                id="pf-payment"
                type="text"
                maxLength={300}
                className={styles.input}
                placeholder="Ex: Pix, cartão de crédito em até 3x, dinheiro"
                value={paymentInput}
                onChange={(e) => setPaymentInput(e.target.value)}
              />
            </div>

            {modalError && <div className={styles.error}>{modalError}</div>}

            <div style={{ display: "flex", justifyContent: "flex-end", gap: "8px", marginTop: "8px" }}>
              <button
                type="button"
                className={styles.btnSecondary}
                onClick={() => setShowModal(false)}
                disabled={saving}
              >
                Cancelar
              </button>
              <button
                type="submit"
                className={styles.btnCopy}
                disabled={saving}
              >
                {saving ? "Salvando..." : "Salvar Alterações"}
              </button>
            </div>
          </form>
        </div>
      )}
    </>
  );
}
