import { useQuery } from "@tanstack/react-query";
import { Link } from "react-router-dom";
import { publicBookingApi } from "@/features/public-booking/api";
import { CACHE } from "@/lib/query/client";
import { publicPageGaps, type PublicPageFields } from "./publicPageChecklist";
import styles from "./PublicBookingBanner.module.css";

type Props = {
  slug: string | null | undefined;
  fields: PublicPageFields;
  onEdit: () => void;
};

/** Mostra o que a paciente ainda não vê na página pública. Some quando está tudo preenchido. */
export function PublicPageChecklist({ slug, fields, onEdit }: Props) {
  // Lê a própria rota pública: conta exatamente os serviços que a paciente vê.
  const publicInfo = useQuery({
    queryKey: ["public-agenda", slug],
    queryFn: () => publicBookingApi.getAgendaInfo(slug as string),
    enabled: Boolean(slug),
    ...CACHE.CATALOG,
  });
  // Sem link não há página para completar (ex.: conta da plataforma, que não
  // pode ter link): a checklist pedia foto e endereço para uma página inexistente.
  if (!slug) return null;
  const servicesCount = publicInfo.data ? publicInfo.data.procedures.length : null;
  const servicesWithoutContent = publicInfo.data
    ? publicInfo.data.procedures.filter((p) => !p.description?.trim() && !p.aftercare?.trim()).length
    : null;
  const gaps = publicPageGaps(fields, servicesCount, servicesWithoutContent);
  if (gaps.length === 0) return null;

  const editorGaps = gaps.filter((g) => g.where === "editor");
  const noServices = gaps.some((g) => g.where === "procedures");

  return (
    <section className={styles.checklist} aria-label="O que falta na sua página de agendamento">
      <p className={styles.checklistTitle}>Sua página de agendamento ainda não mostra:</p>
      <ul className={styles.checklistItems}>
        {gaps.map((g) => (
          <li key={g.key}>{g.label}</li>
        ))}
      </ul>
      <div className={styles.checklistActions}>
        {noServices && (
          <Link to="/procedimentos" className="button button--secondary tap-target">
            Ver procedimentos
          </Link>
        )}
        {editorGaps.length > 0 && (
          <button type="button" className="button button--secondary tap-target" onClick={onEdit}>
            Completar a página
          </button>
        )}
      </div>
    </section>
  );
}
