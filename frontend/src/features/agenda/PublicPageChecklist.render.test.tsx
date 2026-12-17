import { afterEach, describe, expect, it } from "vitest";
import { cleanup, render } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { MemoryRouter } from "react-router-dom";
import { PublicPageChecklist } from "./PublicPageChecklist";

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
