import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import { RouterProvider } from 'react-router-dom'
import { Providers } from '@/app/providers'
import { router } from '@/app/router'
import { Analytics } from '@vercel/analytics/react'
import { initSentry } from '@/lib/telemetry/sentry'
import { captureAttribution, isTrackedUrl } from '@/lib/telemetry/attribution'
import '@fontsource-variable/fraunces';
import '@fontsource-variable/dm-sans';
import '@fontsource-variable/outfit';
import './index.css'

// G-08: Inicializa telemetria do Sentry se configurado no ambiente
initSentry()

// Medição de aquisição: guarda de onde a visita veio (utm/origem) para o cadastro.
captureAttribution()

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <Providers>
      <RouterProvider router={router} />
    </Providers>
    {/* Web Analytics da Vercel: sem cookies, e só nas páginas públicas (nunca no app logado). */}
    <Analytics beforeSend={(event) => (isTrackedUrl(event.url) ? event : null)} />
  </StrictMode>,
)
