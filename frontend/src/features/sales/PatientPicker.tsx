import { useState } from "react";
import { Link } from "react-router-dom";
import { useDebouncedValue } from "@/lib/hooks/useDebouncedValue";
import { usePatients } from "@/features/patients/hooks";
import type { Patient } from "@/features/patients/api";
import styles from "./PatientPicker.module.css";

// Poucos resultados por vez: a lista nunca vira rolagem, ela refina
// digitando. Com centenas de pacientes um <select> era inutilizável.
const MAX_VISIBLE = 5;

/** Busca e seleção de paciente; mostra a escolhida num cartão com "Trocar". */
export function PatientPicker({
  selected,
  onSelect,
  onClear,
}: {
  selected: Patient | null;
  onSelect: (patient: Patient) => void;
  onClear: () => void;
}) {
  const [search, setSearch] = useState("");
  const debounced = useDebouncedValue(search, 300);
  const query = usePatients(debounced);

  if (selected) {
    return (
      <div className={styles.selected}>
        <span className={styles.selectedName}>
          {selected.name}
          {selected.phone && <span className={styles.phone}> · {selected.phone}</span>}
        </span>
        <button type="button" className="button button--secondary tap-target" onClick={onClear}>
          Trocar
        </button>
      </div>
    );
  }

  const patients = query.data ?? [];
  const visible = patients.slice(0, MAX_VISIBLE);

  return (
    <div className={styles.root}>
      <div className={styles.row}>
        <input
          type="search"
          aria-label="Buscar paciente"
          placeholder="Buscar paciente pelo nome…"
          value={search}
          onChange={(e) => setSearch(e.target.value)}
          autoComplete="off"
        />
        <Link to="/pacientes/novo" className={`button button--secondary tap-target ${styles.add}`}>
          + Nova paciente
        </Link>
      </div>

      {query.isPending ? (
        <p className={styles.hint}>Carregando pacientes…</p>
      ) : visible.length === 0 ? (
        <p className={styles.empty}>
          {debounced ? "Nenhuma paciente encontrada." : "Nenhuma paciente cadastrada."}
        </p>
      ) : (
        <>
          <ul className={styles.results} aria-label="Resultados da busca">
            {visible.map((p) => (
              <li key={p.id}>
                <button type="button" className={styles.option} onClick={() => onSelect(p)}>
                  <span>{p.name}</span>
                  {p.phone && <span className={styles.phone}>{p.phone}</span>}
                </button>
              </li>
            ))}
          </ul>
          {patients.length > MAX_VISIBLE && (
            <p className={styles.hint}>Digite mais letras para refinar.</p>
          )}
        </>
      )}
    </div>
  );
}
