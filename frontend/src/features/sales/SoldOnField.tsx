import { formatIsoDate, formatLocalDate, localDateAfter } from "@/lib/format/date";
import styles from "./SoldOnField.module.css";

/** Mesmo limite do backend (`MAX_BACKDATE_DAYS` em sale_service). */
const MAX_BACKDATE_DAYS = 366;

type Props = {
  /** "YYYY-MM-DD" do dia da venda, ou `null` quando foi hoje. */
  value: string | null;
  onChange: (value: string | null) => void;
};

/**
 * RV-03: "A venda foi em outro dia?". Só envia `sold_on` quando a data é diferente de hoje.
 * Datas sempre no dia local (I4): `formatLocalDate`, nunca `toISOString()`.
 */
export function SoldOnField({ value, onChange }: Props) {
  const today = formatLocalDate();
  const min = localDateAfter(-MAX_BACKDATE_DAYS);
  const enabled = value !== null;

  return (
    <div className={styles.box}>
      <label className={styles.toggle}>
        <input
          type="checkbox"
          checked={enabled}
          onChange={(e) => onChange(e.target.checked ? localDateAfter(-1) : null)}
        />
        A venda foi em outro dia?
      </label>
      {enabled && (
        <>
          <label className={styles.box}>
            <span>Dia da venda</span>
            <input
              type="date"
              className={styles.date}
              aria-label="Dia da venda"
              value={value}
              min={min}
              max={today}
              onChange={(e) => onChange(e.target.value)}
            />
          </label>
          <p className={styles.hint}>
            {value ? `A venda entra no caixa e no mês de ${formatIsoDate(value)}. ` : ""}
            O lucro é calculado com as taxas e custos de <strong>hoje</strong>, não os daquele dia.
          </p>
        </>
      )}
    </div>
  );
}

