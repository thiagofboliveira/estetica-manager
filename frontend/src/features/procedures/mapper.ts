import { money, ZERO } from "@/lib/money/money";
import type { ProcedureFormValues } from "./ProcedureForm";

export function toProcedurePayload(values: ProcedureFormValues) {
  const returnInterval =
    values.type === "PRODUCT" || !values.return_interval_days
      ? null
      : parseInt(String(values.return_interval_days), 10);

  const duration =
    values.type === "PRODUCT" || !values.duration_minutes
      ? null
      : parseInt(String(values.duration_minutes), 10);

  return {
    name: values.name.trim(),
    type: values.type,
    price: money(values.price),
    estimated_cost: money(values.estimated_cost || ZERO),
    return_interval_days:
      returnInterval !== null && !isNaN(returnInterval) && returnInterval >= 0
        ? returnInterval
        : null,
    duration_minutes:
      duration !== null && !isNaN(duration) && duration >= 5 && duration <= 480 ? duration : null,
    default_modality: values.default_modality,
    is_invasive: values.is_invasive,
    session_plan: values.session_plan,
    image_url: values.image_url?.trim() ? values.image_url.trim() : null,
    // "" apaga no backend; o assistente então diz que a profissional responde.
    description: values.description?.trim() ?? "",
    preparation: values.preparation?.trim() ?? "",
    aftercare: values.aftercare?.trim() ?? "",
    supplies: (values.supplies ?? []).map((s) => ({
      supply_id: s.supply_id,
      quantity: Number(s.quantity) > 0 ? Number(s.quantity) : 1,
    })),
  };
}
