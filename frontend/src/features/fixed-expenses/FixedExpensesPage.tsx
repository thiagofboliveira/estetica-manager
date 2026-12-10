import { useState } from "react";
import { FixedExpensesList } from "./FixedExpensesList";
import { VariableExpensesList } from "@/features/variable-expenses/VariableExpensesList";

type Tab = "fixed" | "variable";

export function FixedExpensesPage() {
  const [tab, setTab] = useState<Tab>("fixed");
  return (
    <div className="page">
      <div className="tab-group" role="tablist" aria-label="Tipo de despesa">
        <button
          type="button"
          role="tab"
          aria-selected={tab === "fixed"}
          className="tab-button tap-target"
          onClick={() => setTab("fixed")}
        >
          Fixas (todo mês)
        </button>
        <button
          type="button"
          role="tab"
          aria-selected={tab === "variable"}
          className="tab-button tap-target"
          onClick={() => setTab("variable")}
        >
          Do dia a dia
        </button>
      </div>
      {tab === "fixed" ? <FixedExpensesList /> : <VariableExpensesList />}
    </div>
  );
}
