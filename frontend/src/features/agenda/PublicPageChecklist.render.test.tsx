import { afterEach, describe, expect, it, vi } from "vitest";
import { cleanup, render } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { MemoryRouter } from "react-router-dom";

// Sem isto o teste fazia uma chamada real à API (localhost:8000). A conexão
// recusada ficava pendurada e, às vezes, o vitest não terminava no CI.
vi.mock("@/features/public-booking/api", () => ({
  publicBookingApi: { getAgendaInfo: () => new Promise(() => {}) },
}));

const { PublicPageChecklist } = await import("./PublicPageChecklist");

afterEach(cleanup);

function renderChecklist(slug: string | null) {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(
    <QueryClientProvider client={client}>
      <MemoryRouter>
        <PublicPageChecklist slug={slug} fields={{}} onEdit={() => {}} />
      </MemoryRouter>
    </QueryClientProvider>,
  );
}

describe("PublicPageChecklist", () => {
  it("sem link (ex.: conta da plataforma) não pede para completar página nenhuma", () => {
    const { container } = renderChecklist(null);
    expect(container.textContent).toBe("");
  });

  it("com link e perfil vazio, lista o que falta", () => {
    const { container } = renderChecklist("dra-teste");
    expect(container.textContent).toContain("ainda não mostra");
  });
});
