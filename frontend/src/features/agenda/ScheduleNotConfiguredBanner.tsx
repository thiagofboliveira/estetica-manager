import { Link } from "react-router-dom";
import { useWorkHours } from "@/features/schedule/hooks";

/**
 * Enquanto o horário de funcionamento não foi salvo, o link público fica fechado: sem ele a
 * grade cairia na janela padrão em todos os dias, domingo incluído. O aviso some assim que
 * ela salvar (mesmo que mantenha a janela sugerida).
 */
export function ScheduleNotConfiguredBanner() {
  const { data } = useWorkHours();
  if (!data || data.configured) return null;
  return (
    <div
      role="note"
      style={{
        display: "flex",
        alignItems: "center",
        justifyContent: "space-between",
        gap: 12,
        flexWrap: "wrap",
        padding: "12px 14px",
        marginBottom: 16,
        border: "1px solid #f0dcae",
        background: "#fbf6e9",
        borderRadius: 10,
        color: "#8a5a14",
        fontSize: 13.5,
      }}
    >
      <span>
        <strong>Seu link de agendamento está fechado.</strong> As pacientes veem seu perfil, mas só conseguem
        marcar depois que você definir os dias e horários em que atende.
      </span>
      <Link to="/agenda/horarios" className="button tap-target">
        Definir horário
      </Link>
    </div>
  );
}
