// Roda no processo principal do Vitest, antes de os workers nascerem. Fuso e variáveis
// de ambiente precisam estar aqui: mudar process.env.TZ dentro de um teste não afeta
// o Date de um worker que já começou, e o CI não tem .env.local.
export default function setup() {
  // Testes de data rodam sempre no fuso das usuárias, seja qual for o da máquina.
  process.env.TZ = "America/Sao_Paulo";
}
