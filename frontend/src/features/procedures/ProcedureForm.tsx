import { useEffect, useRef, useState } from "react";
import { Controller, useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { z } from "zod";
import { ApiError } from "@/lib/http/client";
import { CurrencyInput } from "@/ui/CurrencyInput";
import { ZERO, applyRate, isZero, mulFractionalQty, percentOf, rate, sub, sum, tryMoney, type Money } from "@/lib/money/money";
import { formatBRL } from "@/lib/money/format";
import type { Modality, Procedure, ProcedureSupplyItem, ProcedureType } from "./api";
import { toast } from "@/ui/ToastContext";
import { SUGGESTED_PROCEDURE_PHOTOS, getProcedurePhoto } from "@/features/public-booking/procedureImages";
import { useSupplies } from "@/features/supplies/useSupplies";
import { useFeatureEnabled } from "@/features/plan-features/usePlanFeatures";
import { compressImage } from "@/features/patients/imageUtils";
import { isUploadedImage, MAX_UPLOADED_IMAGE_CHARS } from "./procedureImage";
import { IconTrash } from "@/ui/icons";

const schema = z.object({
  name: z.string().min(1, "Nome é obrigatório").max(120, "Até 120 caracteres. Use a descrição para o texto longo"),
  type: z.enum(["SERVICE", "PRODUCT"]),
  price: z.string().refine((v) => Number(v) > 0, "Preço deve ser maior que zero"),
  estimated_cost: z.string(),
  return_interval_days: z.string().optional(),
  duration_minutes: z
    .string()
    .optional()
    .refine(
      (v) => !v || (/^\d+$/.test(v) && Number(v) >= 5 && Number(v) <= 480),
      "Duração entre 5 e 480 minutos",
    ),
  default_modality: z.enum(["IN_PERSON", "REMOTE"]),
  is_invasive: z.boolean(),
  session_plan: z.enum(["SINGLE", "MULTIPLE"]),
  // Link (até 500) ou foto enviada pela plataforma (data URL comprimida no navegador).
  image_url: z
    .string()
    .optional()
    .refine(
      (v) => !v || (isUploadedImage(v) ? v.length <= MAX_UPLOADED_IMAGE_CHARS : v.length <= 500),
      "URL da foto deve ter no máximo 500 caracteres",
    ),
  // Conteúdo do assistente da página pública (AST-C1).
  description: z.string().max(500, "Até 500 caracteres").optional(),
  preparation: z.string().max(1500, "Até 1.500 caracteres").optional(),
  aftercare: z.string().max(1500, "Até 1.500 caracteres").optional(),
});

export type ProcedureFormValues = z.infer<typeof schema> & {
  supplies?: ProcedureSupplyItem[];
};

type Props = {
  initial?: Procedure;
  onSubmit: (values: ProcedureFormValues) => Promise<unknown>;
  submitLabel: string;
};

export function ProcedureForm({ initial, onSubmit, submitLabel }: Props) {
  const [serverError, setServerError] = useState<string | null>(null);
  const [saved, setSaved] = useState(false);
  const { data: availableSupplies = [] } = useSupplies();
  const stockEnabled = useFeatureEnabled("stock");
  const [suppliesList, setSuppliesList] = useState<ProcedureSupplyItem[]>(
    initial?.supplies ?? []
  );
  const [selectedSupplyId, setSelectedSupplyId] = useState("");
  const [supplyQty, setSupplyQty] = useState("1");

  const {
    register,
    control,
    watch,
    setValue,
    handleSubmit,
    formState: { errors, isSubmitting },
  } = useForm<ProcedureFormValues>({
    resolver: zodResolver(schema),
    defaultValues: {
      name: initial?.name ?? "",
      type: (initial?.type ?? "SERVICE") as ProcedureType,
      price: initial?.price ?? ZERO,
      estimated_cost: initial?.estimated_cost ?? ZERO,
      return_interval_days: initial?.return_interval_days?.toString() ?? "",
      duration_minutes: initial?.duration_minutes?.toString() ?? "",
      default_modality: (initial?.default_modality ?? "IN_PERSON") as Modality,
      is_invasive: initial?.is_invasive ?? false,
      session_plan: initial?.session_plan ?? "SINGLE",
      image_url: initial?.image_url ?? "",
      description: initial?.description ?? "",
      preparation: initial?.preparation ?? "",
      aftercare: initial?.aftercare ?? "",
    },
  });

  const type = watch("type");
  const name = watch("name");
  const currentImageUrl = watch("image_url");
  const fileInputRef = useRef<HTMLInputElement>(null);
  const [uploading, setUploading] = useState(false);
  const uploaded = isUploadedImage(currentImageUrl);

  async function handlePhotoFile(e: React.ChangeEvent<HTMLInputElement>) {
    const file = e.target.files?.[0];
    e.target.value = ""; // permite escolher o mesmo arquivo de novo
    if (!file) return;
    if (!file.type.startsWith("image/")) {
      toast.error("Escolha um arquivo de imagem (JPG, PNG ou WebP).");
      return;
    }
    setUploading(true);
    try {
      // Vitrine não precisa de foto grande: 800 px deixa a imagem em ~50-120 KB.
      const dataUrl = await compressImage(file, 800, 0.78);
      if (dataUrl.length > MAX_UPLOADED_IMAGE_CHARS) {
        toast.error("A foto ficou grande demais. Tente outra imagem.");
        return;
      }
      setValue("image_url", dataUrl, { shouldDirty: true, shouldValidate: true });
    } catch {
      toast.error("Não consegui ler essa imagem. Tente outra foto.");
    } finally {
      setUploading(false);
    }
  }

  const activePreview = currentImageUrl?.trim() || (name ? getProcedurePhoto(name) : "");

  useEffect(() => {
    if (initial?.supplies) {
      setSuppliesList(initial.supplies);
    }
  }, [initial?.supplies]);

  // Qualquer edição após salvar invalida o "Salvo com sucesso"
  useEffect(() => {
    const sub = watch(() => setSaved(false));
    return () => sub.unsubscribe();
  }, [watch]);

  // Dinheiro de ponta a ponta em Decimal (I1): nada de Number/toFixed.
  const costOf = (raw: string | null | undefined): Money => tryMoney(raw) ?? ZERO;

  const handleAddSupply = () => {
    if (!selectedSupplyId) return;
    const supply = availableSupplies.find((s) => s.id === selectedSupplyId);
    if (!supply) return;

    const parsedQty = parseFloat(supplyQty);
    const qty = Number.isFinite(parsedQty) && parsedQty > 0 ? parsedQty : 1;
    const existingIndex = suppliesList.findIndex((item) => item.supply_id === supply.id);

    if (existingIndex >= 0) {
      const updated = [...suppliesList];
      const newQty = Number(updated[existingIndex].quantity) + qty;
      updated[existingIndex] = {
        ...updated[existingIndex],
        quantity: newQty,
        subtotal_cost: supply.cost_price ? mulFractionalQty(costOf(supply.cost_price), newQty) : undefined,
      };
      setSuppliesList(updated);
    } else {
      setSuppliesList([
        ...suppliesList,
        {
          supply_id: supply.id,
          quantity: qty,
          supply_name: supply.name,
          unit_measure: supply.unit_measure,
          cost_price: supply.cost_price ?? null,
          subtotal_cost: supply.cost_price ? mulFractionalQty(costOf(supply.cost_price), qty) : undefined,
        },
      ]);
    }
    setSelectedSupplyId("");
    setSupplyQty("1");
    toast.success(`Insumo "${supply.name}" adicionado à ficha técnica!`);
  };

  const handleUpdateSupplyQty = (supplyId: string, newQty: number) => {
    if (newQty <= 0) {
      handleRemoveSupply(supplyId);
      return;
    }
    setSuppliesList((prev) =>
      prev.map((item) => {
        if (item.supply_id === supplyId) {
          const cost = costOf(item.cost_price);
          return {
            ...item,
            quantity: newQty,
            subtotal_cost: !isZero(cost) ? mulFractionalQty(cost, newQty) : undefined,
          };
        }
        return item;
      })
    );
  };

  const handleRemoveSupply = (supplyId: string) => {
    setSuppliesList((prev) => prev.filter((item) => item.supply_id !== supplyId));
  };

  const totalSuppliesCost: Money = sum(
    suppliesList.map((item) => mulFractionalQty(costOf(item.cost_price), Number(item.quantity || 0))),
  );

  // Margem bruta ESTIMADA (preço − custo estimado), só para exibição aqui; o lucro real vem da API.
  const priceVal: Money = tryMoney(watch("price")) ?? ZERO;
  const currentCostVal: Money = tryMoney(watch("estimated_cost")) ?? ZERO;
  const currentProfit: Money = sub(priceVal, currentCostVal);
  const currentMarginPct = percentOf(currentProfit, priceVal);

  const submit = handleSubmit(async (values) => {
    setServerError(null);
    setSaved(false);
    try {
      await onSubmit({ ...values, supplies: suppliesList });
      setSaved(true);
      toast.success("Procedimento salvo com sucesso!");
    } catch (e) {
      setServerError(e instanceof ApiError ? e.message : "Não consegui salvar. Tenta de novo?");
    }
  });

  return (
    <form onSubmit={submit} noValidate className="form">
      <label className="form__field">
        <span>Nome *</span>
        <input {...register("name")} maxLength={120} />
        {errors.name && <span role="alert">{errors.name.message}</span>}
      </label>

      <fieldset className="form__field">
        <legend>Tipo</legend>
        <label>
          <input type="radio" value="SERVICE" {...register("type")} /> Serviço (procedimento)
        </label>
        <label>
          <input type="radio" value="PRODUCT" {...register("type")} /> Produto
        </label>
      </fieldset>

      <div className="form__field" style={{ marginTop: "8px", marginBottom: "8px" }}>
        <span style={{ fontWeight: 600, fontSize: "0.95rem" }}>Foto do Procedimento (Vitrine & Agendamento)</span>
        <p style={{ margin: "2px 0 8px", fontSize: "0.82rem", color: "#6a6157" }}>
          Foto exibida para os pacientes na agenda pública e catálogo.
        </p>

        <div style={{ display: "flex", gap: "14px", alignItems: "flex-start" }}>
          {activePreview ? (
            <div style={{ position: "relative", flexShrink: 0 }}>
              <img
                src={activePreview}
                alt="Preview do procedimento"
                style={{
                  width: "110px",
                  height: "75px",
                  objectFit: "cover",
                  borderRadius: "8px",
                  border: "1px solid #e7e1d8",
                }}
              />
              {currentImageUrl && (
                <button
                  type="button"
                  onClick={() => setValue("image_url", "", { shouldDirty: true })}
                  style={{
                    position: "absolute",
                    top: "-6px",
                    right: "-6px",
                    background: "#b4473c",
                    color: "#fff",
                    border: "none",
                    borderRadius: "50%",
                    width: "20px",
                    height: "20px",
                    fontSize: "11px",
                    cursor: "pointer",
                    display: "flex",
                    alignItems: "center",
                    justifyContent: "center",
                  }}
                  title="Remover foto personalizada (usar automática)"
                >
                  ✕
                </button>
              )}
            </div>
          ) : null}

          <div style={{ flex: 1 }}>
            <input
              ref={fileInputRef}
              type="file"
              accept="image/jpeg,image/png,image/webp"
              onChange={handlePhotoFile}
              hidden
            />
            <button
              type="button"
              className="button button--secondary tap-target"
              onClick={() => fileInputRef.current?.click()}
              disabled={uploading}
              style={{ marginBottom: "8px" }}
            >
              {uploading ? "Preparando a foto…" : uploaded ? "Trocar foto" : "Enviar foto"}
            </button>
            {uploaded ? (
              <p style={{ margin: "0 0 4px", fontSize: "0.82rem", color: "#6a6157" }}>
                Foto enviada do seu aparelho. Toque no ✕ para remover.
              </p>
            ) : (
              <input
                {...register("image_url")}
                placeholder="Ou cole o link de uma foto (https://...)"
                style={{ width: "100%", fontSize: "16px" }}
              />
            )}
            {errors.image_url && (
              <span role="alert" style={{ color: "#b4473c", fontSize: "0.8rem", display: "block", marginTop: "2px" }}>
                {errors.image_url.message}
              </span>
            )}

            <div style={{ marginTop: "8px" }}>
              <span style={{ fontSize: "0.78rem", color: "#6a6157", display: "block", marginBottom: "4px" }}>
                Ou selecione uma foto da nossa biblioteca clínica:
              </span>
              <div style={{ display: "flex", flexWrap: "wrap", gap: "6px" }}>
                {SUGGESTED_PROCEDURE_PHOTOS.map((photo) => (
                  <button
                    key={photo.label}
                    type="button"
                    onClick={() => setValue("image_url", photo.url, { shouldDirty: true })}
                    style={{
                      fontSize: "0.74rem",
                      padding: "3px 8px",
                      borderRadius: "12px",
                      border: currentImageUrl === photo.url ? "1.5px solid #b7791f" : "1px solid #d6cec2",
                      background: currentImageUrl === photo.url ? "#f6ecd5" : "#faf8f5",
                      color: currentImageUrl === photo.url ? "#8a5a14" : "#4a443d",
                      cursor: "pointer",
                    }}
                  >
                    {photo.label}
                  </button>
                ))}
              </div>
            </div>
          </div>
        </div>
      </div>

      <label className="form__field">
        <span>Preço *</span>
        <Controller
          control={control}
          name="price"
          render={({ field }) => (
            <CurrencyInput
              value={field.value as Money}
              onChange={(v) => field.onChange(v)}
              aria-label="Preço"
            />
          )}
        />
        {errors.price && <span role="alert">{errors.price.message}</span>}
      </label>

      <label className="form__field">
        <div style={{ display: "flex", justifyContent: "space-between", alignItems: "baseline", flexWrap: "wrap", gap: "4px" }}>
          <span>Custo estimado</span>
          <button
            type="button"
            className="button--text"
            style={{ fontSize: "0.78rem", color: "#8a5a14", cursor: "pointer", background: "none", border: "none", padding: "0 2px", textDecoration: "underline" }}
            onClick={() => {
              const p = tryMoney(watch("price")) ?? ZERO;
              const defaultCost = !isZero(p) ? applyRate(p, rate("0.20")) : ("30.00" as Money);
              setValue("estimated_cost", defaultCost, { shouldDirty: true });
              toast.show(`Custo estimado em 20% (${defaultCost}).`, "info");
            }}
          >
            Não sei agora (estimar 20% do preço)
          </button>
        </div>
        <Controller
          control={control}
          name="estimated_cost"
          render={({ field }) => (
            <CurrencyInput
              value={field.value as Money}
              onChange={(v) => field.onChange(v)}
              aria-label="Custo estimado"
            />
          )}
        />
        <span style={{ fontSize: "0.76rem", color: "#6a6157" }}>
          Insumos e materiais consumidos na sessão. Você pode ajustar a qualquer momento.
        </span>
      </label>

      {/* SEÇÃO DA FICHA TÉCNICA DE INSUMOS (só com estoque no plano) */}
      {stockEnabled && (
      <div
        style={{
          marginTop: "12px",
          marginBottom: "16px",
          padding: "16px",
          background: "#faf8f5",
          borderRadius: "12px",
          border: "1.5px solid #e7e1d8",
        }}
      >
        <div
          style={{
            display: "flex",
            justifyContent: "space-between",
            alignItems: "flex-start",
            flexWrap: "wrap",
            gap: "8px",
          }}
        >
          <div>
            <h3
              style={{
                margin: 0,
                fontSize: "0.98rem",
                fontWeight: 600,
                color: "#2a2622",
                display: "flex",
                alignItems: "center",
                gap: "6px",
              }}
            >
              Ficha Técnica do Procedimento (Baixa Automática)
            </h3>
            <p style={{ margin: "3px 0 0", fontSize: "0.82rem", color: "#6a6157" }}>
              Insumos e doses que este procedimento consome. O sistema dará baixa no estoque automaticamente a cada sessão realizada ou venda.
            </p>
          </div>
          {suppliesList.length > 0 && !isZero(totalSuppliesCost) && (
            <button
              type="button"
              onClick={() => {
                setValue("estimated_cost", totalSuppliesCost, { shouldDirty: true });
                toast.show(`Custo estimado atualizado para ${formatBRL(totalSuppliesCost)} com base na ficha!`, "info");
              }}
              style={{
                background: "#f6ecd5",
                color: "#8a5a14",
                border: "1px solid #b7791f",
                borderRadius: "6px",
                padding: "5px 12px",
                fontSize: "0.8rem",
                fontWeight: 600,
                cursor: "pointer",
              }}
            >
              Usar custo da ficha ({formatBRL(totalSuppliesCost)})
            </button>
          )}
        </div>

        {/* Adicionar Insumo */}
        <div style={{ display: "flex", gap: "8px", marginTop: "14px", flexWrap: "wrap" }}>
          <select
            value={selectedSupplyId}
            onChange={(e) => setSelectedSupplyId(e.target.value)}
            style={{
              flex: "1 1 240px",
              padding: "8px 10px",
              borderRadius: "6px",
              border: "1px solid #d6cec2",
              fontSize: "0.85rem",
              background: "#fff",
            }}
          >
            <option value="">Selecione um insumo do estoque...</option>
            {availableSupplies.map((s) => (
              <option key={s.id} value={s.id}>
                {s.name} ({s.unit_measure}) {s.cost_price ? `• Custo: ${formatBRL(costOf(s.cost_price))}` : ""} • Saldo: {s.current_stock}
              </option>
            ))}
          </select>

          <div style={{ display: "flex", alignItems: "center", gap: "4px" }}>
            <span style={{ fontSize: "0.8rem", color: "#5c554b" }}>Dose/Qtd:</span>
            <input
              type="number"
              step="any"
              min="0.01"
              value={supplyQty}
              onChange={(e) => setSupplyQty(e.target.value)}
              style={{
                width: "80px",
                padding: "8px",
                borderRadius: "6px",
                border: "1px solid #d6cec2",
                fontSize: "0.85rem",
                background: "#fff",
              }}
            />
          </div>

          <button
            type="button"
            onClick={handleAddSupply}
            disabled={!selectedSupplyId}
            style={{
              padding: "8px 14px",
              background: selectedSupplyId ? "#0f766e" : "#a39a8e",
              color: "#fff",
              border: "none",
              borderRadius: "6px",
              fontSize: "0.85rem",
              fontWeight: 500,
              cursor: selectedSupplyId ? "pointer" : "not-allowed",
            }}
          >
            + Adicionar
          </button>
        </div>

        {/* Lista de Insumos da Ficha */}
        <div style={{ marginTop: "12px" }}>
          {suppliesList.length === 0 ? (
            <div
              style={{
                padding: "14px",
                background: "#fff",
                borderRadius: "8px",
                border: "1px dashed #d6cec2",
                textAlign: "center",
                fontSize: "0.82rem",
                color: "#6a6157",
              }}
            >
              Nenhum insumo vinculado ainda. Selecione um insumo acima para automatizar o controle de estoque e custo real.
            </div>
          ) : (
            <div style={{ display: "flex", flexDirection: "column", gap: "6px" }}>
              {suppliesList.map((item) => {
                const supply = availableSupplies.find((s) => s.id === item.supply_id);
                const name = item.supply_name || supply?.name || "Insumo";
                const unit = item.unit_measure || supply?.unit_measure || "UN";
                const unitCost = costOf(item.cost_price || supply?.cost_price);
                const subtotal = mulFractionalQty(unitCost, Number(item.quantity));

                return (
                  <div
                    key={item.supply_id}
                    style={{
                      display: "flex",
                      alignItems: "center",
                      justifyContent: "space-between",
                      background: "#fff",
                      padding: "8px 12px",
                      borderRadius: "6px",
                      border: "1px solid #e7e1d8",
                      fontSize: "0.85rem",
                      gap: "8px",
                      flexWrap: "wrap",
                    }}
                  >
                    <div style={{ display: "flex", alignItems: "center", gap: "8px", flex: "1 1 200px" }}>
                      <span style={{ fontWeight: 600, color: "#38342d" }}>{name}</span>
                      <span
                        style={{
                          fontSize: "0.72rem",
                          background: "#f3efe9",
                          padding: "2px 6px",
                          borderRadius: "4px",
                          color: "#5c554b",
                          fontWeight: 500,
                        }}
                      >
                        {unit}
                      </span>
                    </div>

                    <div style={{ display: "flex", alignItems: "center", gap: "12px" }}>
                      <div style={{ display: "flex", alignItems: "center", gap: "4px" }}>
                        <span style={{ fontSize: "0.78rem", color: "#6a6157" }}>Qtd:</span>
                        <input
                          type="number"
                          step="any"
                          value={item.quantity}
                          onChange={(e) => handleUpdateSupplyQty(item.supply_id, parseFloat(e.target.value) || 0)}
                          style={{
                            width: "65px",
                            padding: "4px 6px",
                            fontSize: "0.82rem",
                            borderRadius: "4px",
                            border: "1px solid #d6cec2",
                          }}
                        />
                      </div>

                      <div style={{ textAlign: "right", minWidth: "90px" }}>
                        <div style={{ fontSize: "0.82rem", fontWeight: 600, color: "#2a2622" }}>
                          {formatBRL(subtotal)}
                        </div>
                        {!isZero(unitCost) && (
                          <div style={{ fontSize: "0.72rem", color: "#6a6157" }}>
                            {formatBRL(unitCost)} / {unit}
                          </div>
                        )}
                      </div>

                      <button
                        type="button"
                        onClick={() => handleRemoveSupply(item.supply_id)}
                        style={{
                          background: "none",
                          border: "none",
                          color: "#b4473c",
                          cursor: "pointer",
                          padding: "4px",
                          fontSize: "1rem",
                        }}
                        title="Remover da ficha técnica"
                        aria-label="Remover da ficha técnica"
                      >
                        <IconTrash width="16" height="16" />
                      </button>
                    </div>
                  </div>
                );
              })}

              {/* Barra de Lucratividade em Tempo Real */}
              <div
                style={{
                  marginTop: "8px",
                  padding: "10px 14px",
                  background: "#eef3ef",
                  borderRadius: "8px",
                  border: "1px solid #cfdcd3",
                  display: "flex",
                  justifyContent: "space-between",
                  alignItems: "center",
                  flexWrap: "wrap",
                  gap: "8px",
                  fontSize: "0.85rem",
                }}
              >
                <div>
                  <span style={{ color: "#2c4335", fontWeight: 600 }}>Custo Total em Insumos: </span>
                  <span style={{ color: "#3b5846", fontWeight: 700 }}>{formatBRL(totalSuppliesCost)}</span>
                </div>
                {!isZero(priceVal) && (
                  <div>
                    <span style={{ color: "#2c4335" }}>Margem Bruta Estimada: </span>
                    <span
                      style={{
                        color: currentMarginPct >= 50 ? "#3b5846" : "#8a5a14",
                        fontWeight: 700,
                      }}
                    >
                      {currentMarginPct}% ({formatBRL(currentProfit)} de lucro)
                    </span>
                  </div>
                )}
              </div>
            </div>
          )}
        </div>
      </div>
      )}

      {type === "SERVICE" && (
        <fieldset className="form__field">
          <legend>O que as pacientes perguntam</legend>
          <span style={{ fontSize: "0.8rem", color: "#6a6157" }}>
            Aparece no chat do seu link de agendamento. Deixe em branco o que preferir responder você mesma.
          </span>
          {(
            [
              ["description", "Como funciona (curto)", "Ex: Limpeza profunda com extração e máscara calmante.", 500, 2],
              ["preparation", "Preparo antes", "Ex: Vir sem maquiagem; suspender ácidos 3 dias antes.", 1500, 3],
              ["aftercare", "Cuidados depois", "Ex: Evitar sol e maquiagem por 48 horas; usar protetor.", 1500, 3],
            ] as const
          ).map(([field, label, placeholder, max, rows]) => (
            <label key={field} className="form__field">
              <span>{label}</span>
              <textarea {...register(field)} rows={rows} maxLength={max} placeholder={placeholder} />
              {errors[field] && (
                <span role="alert" className="form__error">
                  {errors[field]?.message}
                </span>
              )}
            </label>
          ))}
        </fieldset>
      )}

      <fieldset className="form__field">
        <legend>Sessões</legend>
        <label>
          <input type="radio" value="SINGLE" {...register("session_plan")} /> Sessão única
        </label>
        <label>
          <input type="radio" value="MULTIPLE" {...register("session_plan")} /> Múltiplas sessões
        </label>
      </fieldset>

      <label className="form__field" style={{ flexDirection: "row", alignItems: "center", gap: "8px" }}>
        <input type="checkbox" {...register("is_invasive")} />
        <span>Procedimento invasivo</span>
      </label>

      {type === "SERVICE" && (
        <>
          <fieldset className="form__field">
            <legend>Modalidade padrão</legend>
            <label>
              <input type="radio" value="IN_PERSON" {...register("default_modality")} /> Presencial (consultório)
            </label>
            <label>
              <input type="radio" value="REMOTE" {...register("default_modality")} /> Remoto / Videochamada
            </label>
          </fieldset>

          <label className="form__field">
            <span>Duração do atendimento (minutos)</span>
            <input
              {...register("duration_minutes")}
              type="number"
              inputMode="numeric"
              min={5}
              max={480}
              placeholder="ex: 60"
            />
            {errors.duration_minutes && (
              <span role="alert" className="form__error">
                {errors.duration_minutes.message}
              </span>
            )}
            <span style={{ fontSize: "0.76rem", color: "#6a6157" }}>
              A agenda reserva esse tempo. Vazio = horário padrão da agenda.
            </span>
          </label>

          <label className="form__field">
            <div style={{ display: "flex", justifyContent: "space-between", alignItems: "baseline", flexWrap: "wrap", gap: "4px" }}>
              <span>Retorno recomendado (dias)</span>
              <button
                type="button"
                className="button--text"
                style={{ fontSize: "0.78rem", color: "#8a5a14", cursor: "pointer", background: "none", border: "none", padding: "0 2px", textDecoration: "underline" }}
                onClick={() => {
                  setValue("return_interval_days", "30", { shouldDirty: true });
                  toast.show("Retorno sugerido para 30 dias.", "info");
                }}
              >
                Não sei agora (usar 30 dias)
              </button>
            </div>
            <input
              {...register("return_interval_days")}
              type="number"
              min={0}
              placeholder="ex: 30"
            />
            <span style={{ fontSize: "0.76rem", color: "#6a6157" }}>
              Intervalo para alimentar a fila inteligente "Quem chamar hoje?".
            </span>
          </label>
        </>
      )}

      {serverError && (
        <p role="alert" className="form__error">
          {serverError}
        </p>
      )}

      {saved && !serverError && (
        <p role="status" className="form__success">
          Salvo com sucesso.
        </p>
      )}

      <button type="submit" disabled={isSubmitting} className="tap-target">
        {isSubmitting ? "Salvando…" : submitLabel}
      </button>
    </form>
  );
}
