import { Link } from "react-router-dom";
import { useDebouncedValue } from "@/lib/hooks/useDebouncedValue";
import { usePhoneMatches } from "./hooks";

/**
 * Aviso (nunca bloqueio) de que já existe cliente com este telefone. Mãe e filha costumam
 * dividir o número: a decisão de cadastrar mesmo assim é da profissional.
 */
export function PhoneMatchWarning({ phone, ignoreId }: { phone: string; ignoreId?: string }) {
  const debounced = useDebouncedValue(phone, 400);
  const { data } = usePhoneMatches(debounced);
  const matches = (data ?? []).filter((m) => m.id !== ignoreId);
  if (matches.length === 0) return null;
  return (
    <p
      role="status"
      style={{
        margin: "-6px 0 8px",
        padding: "8px 10px",
        borderRadius: 8,
        background: "#fbf6e9",
        border: "1px solid #f0dcae",
        color: "#8a5a14",
        fontSize: 13.5,
      }}
    >
      Já existe paciente com este telefone:{" "}
      {matches.map((m, i) => (
        <span key={m.id}>
          {i > 0 && ", "}
          <Link to={`/pacientes/${m.id}`}>{m.name}</Link>
        </span>
      ))}
      . Se for a mesma pessoa, abra a ficha dela em vez de cadastrar de novo. Se for outra pessoa (por exemplo, da
      família), pode continuar.
    </p>
  );
}
