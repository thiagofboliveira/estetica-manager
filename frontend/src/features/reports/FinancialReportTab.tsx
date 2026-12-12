import { useState } from "react";
import { toast } from "@/ui/ToastContext";
import { ExpensesByCategoryChart } from "@/features/dashboard/ExpensesByCategoryChart";
import { useMonthlySeries } from "@/features/dashboard/hooks";
import { IconDownload, IconWallet } from "@/ui/icons";
import { downloadCsv } from "./exportApi";
import { MonthlyEvolutionChart } from "./MonthlyEvolutionChart";
import { MonthlyProcedureTable } from "./MonthlyProcedureTable";
import styles from "./ReportsPage.module.css";

type Props = {
  scope?: "me" | "clinic";
  professional_id?: string;
};

export function FinancialReportTab({ scope, professional_id }: Props) {
  const [exporting, setExporting] = useState(false);
  const [months, setMonths] = useState(6);
  const [pickedMonth, setPickedMonth] = useState<string | null>(null);
  // Mesma query do gráfico (cache compartilhado): só para saber quais meses oferecer.
  const series = useMonthlySeries({ months, scope, professional_id });
  const monthOptions = series.data?.points.map((p) => p.year_month) ?? [];
  const currentMonth = monthOptions[monthOptions.length - 1];
  const selected =
    pickedMonth && monthOptions.includes(pickedMonth) ? pickedMonth : currentMonth;

  async function handleExportSales() {
    try {
      setExporting(true);
      await downloadCsv("sales", "relatorio-vendas.csv");
    } catch {
      toast.error("Não foi possível gerar a exportação de vendas no momento.");
    } finally {
      setExporting(false);
    }
  }

  return (
    <div className={styles.page}>
      <div className={styles.sectionHeader}>
        <div className={styles.sectionTitleGroup}>
          <div className={styles.sectionIcon}>
            <IconWallet width="18" height="18" />
          </div>
          <div>
            <h2 className={styles.sectionTitle}>Evolução financeira</h2>
            <p className={styles.sectionSubtitle}>
              Como o faturamento e o lucro real mudaram mês a mês
            </p>
          </div>
        </div>
        <button
          type="button"
          className={styles.exportBtn}
          onClick={handleExportSales}
          disabled={exporting}
        >
          <IconDownload width="16" height="16" />
          <span>{exporting ? "Baixando…" : "Exportar Vendas (CSV)"}</span>
        </button>
      </div>

      <MonthlyEvolutionChart
        months={months}
        onMonthsChange={setMonths}
        scope={scope}
        professional_id={professional_id}
      />

      {selected && series.data?.has_any_data && (
        <MonthlyProcedureTable
          monthOptions={monthOptions}
          selected={selected}
          onSelect={setPickedMonth}
          scope={scope}
          professional_id={professional_id}
        />
      )}

      <ExpensesByCategoryChart params={{ scope, professional_id }} />
    </div>
  );
}
