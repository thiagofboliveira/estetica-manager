import type { CampaignTemplate } from "./campaignsApi";

export const MONTH_NAMES = [
  "Todos os Meses",
  "Janeiro",
  "Fevereiro",
  "Março",
  "Abril",
  "Maio",
  "Junho",
  "Julho",
  "Agosto",
  "Setembro",
  "Outubro",
  "Novembro",
  "Dezembro",
];

export const CAMPAIGN_CATEGORIES = [
  { id: "all", label: "Todas as Campanhas" },
  { id: "promos", label: "📢 Promoções" },
  { id: "retencao", label: "🎯 Retenção" },
  { id: "reativacao", label: "✨ Reativação VIP" },
  { id: "aniversario", label: "🎂 Aniversários" },
  { id: "outros", label: "💡 Outros" },
];

export const CATEGORY_LABELS: Record<string, string> = {
  promos: "Promoção",
  retencao: "Retenção",
  reativacao: "Reativação",
  aniversario: "Aniversário",
  outros: "Outros",
};

export const FALLBACK_TEMPLATES: CampaignTemplate[] = [
  {
    id: "sys_botox_day",
    title: "💉 Botox Day Especial",
    category: "promos",
    description: "Campanha para preencher a agenda em um dia dedicado à aplicação de toxina botulínica.",
    message_text: "Oi {nome}! ✨ Passando com uma super novidade: nesta semana teremos nosso Botox Day exclusivo na clínica! Reservamos condições muito especiais para você garantir seu rejuvenescimento e prevenção de linhas de expressão com segurança médica. Temos poucas vagas para esse dia, posso reservar seu horário com a gente?",
    is_system: true,
    is_active: true,
  },
  {
    id: "sys_glow_station",
    title: "🌸 Protocolo Glow & Renovação Facial",
    category: "promos",
    description: "Oferta especial de limpeza de pele profunda associada a peeling iluminador.",
    message_text: "Olá {nome}! 🌸 Como está sua rotina de cuidados com a pele? Preparamos um protocolo exclusivo de Limpeza de Pele Profunda + Hidratação com LED neste mês para devolver o viço e o glow natural do seu rosto. Vamos marcar seu momento de autocuidado?",
    is_system: true,
    is_active: true,
  },
  {
    id: "sys_reactivation_vip",
    title: "✨ Sentimos sua Falta (Condição VIP)",
    category: "reativacao",
    description: "Mensagem calorosa para pacientes que não visitam a clínica há mais de 60 dias.",
    message_text: "Oi {nome}, tudo bem com você? Sentimos sua falta aqui na clínica! Pensando em você, separamos um mimo exclusivo de 15% de desconto no seu próximo procedimento neste mês. Que tal tirar uma horinha essa semana para relaxar e se cuidar?",
    is_system: true,
    is_active: true,
  },
  {
    id: "sys_friend_referral",
    title: "🎁 Traga uma Amiga & Ganhe Mimo",
    category: "promos",
    description: "Campanha de indicação onde a paciente e a amiga ganham benefícios.",
    message_text: "Oi {nome}! Sabia que se cuidar acompanhada é ainda melhor? Durante este mês, se você vier fazer um procedimento e trouxer uma amiga, ambas ganham uma Revitalização Facial de presente! Qual dia fica melhor para virem juntas?",
    is_system: true,
    is_active: true,
  },
  {
    id: "sys_birthday_gift",
    title: "🎂 Mimo de Aniversário Especial",
    category: "aniversario",
    description: "Parabéns especial para aniversariantes do mês com presente exclusivo.",
    message_text: "Oi {nome}! 🎉 Passando para desejar um Feliz Aniversário! Preparamos um presente especial para você: um mimo exclusivo no seu próximo procedimento este mês. Quando podemos agendar seu momento de cuidado?",
    is_system: true,
    is_active: true,
  },
  {
    id: "sys_maintenance_alert",
    title: "🎯 Lembrete de Manutenção Preventiva",
    category: "retencao",
    description: "Convite para retoque ou manutenção periódica de procedimentos faciais/corporais.",
    message_text: "Oi {nome}! ✨ Lembrei de você hoje. Já está na hora de fazermos a manutenção do seu procedimento para garantir o melhor resultado e longevidade. Como está sua agenda essa semana?",
    is_system: true,
    is_active: true,
  },
];
