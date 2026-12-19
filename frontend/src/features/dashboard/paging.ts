/** Página atual sem sair do intervalo (a lista pode encolher). */
export function clampPage(page: number, total: number, pageSize: number) {
  const pageCount = Math.max(1, Math.ceil(total / pageSize));
  return { pageCount, current: Math.min(page, pageCount - 1) };
}
