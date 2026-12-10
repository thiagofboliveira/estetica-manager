import { IconAlertTriangle } from "@/ui/icons";

/** Alerta clínico da anamnese, visível no card antes de atender (alergia, gestação etc.). */
export function RiskAlertChip({ alerts }: { alerts?: string[] }) {
  if (!alerts || alerts.length === 0) return null;
  return (
    <span
      role="note"
      title={alerts.join("\n")}
      style={{
        display: "inline-flex",
        alignItems: "flex-start",
        gap: "4px",
        fontSize: "12px",
        fontWeight: 600,
        color: "#8a5a14",
        background: "#fbf6e9",
        border: "1px solid #f0dcae",
        borderRadius: "6px",
        padding: "3px 8px",
        maxWidth: "100%",
      }}
    >
      <IconAlertTriangle width="13" height="13" />
      <span>Atenção: {alerts.join(" · ")}</span>
    </span>
  );
}
