import { Link } from "react-router-dom";
import { useWorkHours } from "@/features/schedule/hooks";

/**
 * Enquanto o horário de funcionamento não foi salvo, vale a janela padrão em TODOS os dias:
 * o link público oferece horários no domingo e a profissional só descobre quando chega o
 * agendamento. O aviso some assim que ela salvar (mesmo que mantenha 8h às 18h).
 */
export function ScheduleNotConfiguredBanner() {
  const { data } = useWorkHours();
  if (!data || data.configured) return null;
  // A janela padrão vem das configurações da agenda (não é sempre 8h–18h).
  const first = data.days[0];
  const window = first ? ` das ${first.start_time.slice(0, 5)} às ${first.end_time.slice(0, 5)}` : "";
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
        <strong>Defina seu horário de funcionamento.</strong> Enquanto não definir, o link público oferece horários
        em todos os dias, inclusive domingo,{window}.
      </span>
      <Link to="/agenda/horarios" className="button tap-target">
        Definir horário
      </Link>
    </div>
  );
}
