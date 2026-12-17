# Guia de estilo do Lumina Manager

Um tom só em todas as telas: calmo, direto e de quem entende de estética.
Este guia vale para o app logado. A landing e a página pública de agendamento seguem a mesma linha, mas têm tarefas próprias.

## Tom

- A marca é **Lumina Manager**. Não usar "Estética Manager".
- Sem emojis na interface. Ícones vêm de `@/ui/icons` (SVG, herdam a cor do texto).
  - Exceção: o texto das mensagens de WhatsApp que a profissional envia para a paciente pode ter emoji, porque é a voz dela, não a do app.
  - Símbolos tipográficos simples continuam valendo: ✓ ✕ ★ → ↗ ↓.
- Títulos na fonte serifada (`--heading`), corpo na sans (`--sans`).
- Frases em caixa de sentença: "Meta do mês", não "Meta Do Mês".
- Falar como gente: "Não consegui salvar a meta. Tente de novo." em vez de "Erro ao salvar".
- Nunca mostrar ao usuário id, hash, rota ou método HTTP.

## Glossário

| Use | Não use | Onde aparece |
|---|---|---|
| Paciente, pacientes | Cliente, clientes | Em todo o app |
| Pacientes inativas | Clientes paradas | Relacionamento, modelos de mensagem |
| Horários livres | Modo Ocupado | Barra do topo, agenda |
| Avisos ligados / desligados | Avisos Lig. / Desl. | Botão de notificações |
| Toda a clínica | Toda a Clínica | Seletor de visão |
| Só eu | Meu Atendimento | Seletor de visão |
| Somando N profissionais | Consolidado (N profissionais) | Seletor de visão |
| Início | Dashboard | Menu, botões "Ir para o Início" |
| Relatórios | Reports, Dashboard do mês | Menu, link "Ver o mês completo" |
| Despesas fixas | Despesas Fixas | Menu |
| Simulador de preço | Simulador de Preço | Menu |
| Estoque e insumos | Estoque & Insumos | Menu |
| Clube VIP | Clube VIP & Fidelidade | Menu |
| Meta do mês | Meta de Faturamento Mensal | Resumo do mês |

Termos novos entram aqui antes de entrar na tela.

## Início

O Início responde três perguntas, nesta ordem:

1. **Quem eu atendo hoje:** próximo atendimento e a agenda do dia.
2. **Quem eu preciso chamar:** a fila "Para fazer agora".
3. **Quanto eu ganhei:** a faixa de lucro, com link para o mês completo.

Meta, procedimento campeão, retorno do investimento e alertas de margem ficam em Relatórios, na aba Financeiro.

## Meta do mês

A meta sugerida vem do histórico (média dos meses fechados com venda, mais 10%, arredondada para cima em R$ 100).
Quando a meta definida passa de 1,5 vez a sugestão, o resumo do mês mostra a média recente e oferece a sugestão com um toque.

## Tokens

Definidos em `frontend/src/index.css`. Use o token em vez do número solto em CSS novo.

**Espaço** (degraus de 4px): `--space-1` 4px, `--space-2` 8px, `--space-3` 12px, `--space-4` 16px, `--space-5` 20px, `--space-6` 24px, `--space-8` 32px.

**Raio:** `--radius-sm` 8px (botões, campos), `--radius-md` 12px (blocos internos), `--radius-lg` 16px (cartões).

**Texto:** `--text-xs` 12px, `--text-sm` 13px, `--text-base` 15px, `--text-lg` 18px, `--text-xl` 20px, `--text-2xl` 26px.

**Cor e fonte:** já existiam (`--bg-card`, `--border`, `--text-h`, `--text-muted`, `--accent`, `--danger`, `--heading`, `--sans` e os demais), com versão clara e escura.

**Toque:** `--tap` é a altura mínima de qualquer coisa clicável no celular.

## Log de auditoria

Cada ação feita por alguém da plataforma na conta de uma profissional aparece como uma frase:
"Thiago, como Fabiana, editou o perfil público". Sem hash, sem rota, sem código de status.
O resultado aparece em palavras: feito, recusado ou falhou.
