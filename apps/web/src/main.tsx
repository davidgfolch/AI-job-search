import { StrictMode } from 'react';
import { createRoot } from 'react-dom/client';
import { BrowserRouter } from 'react-router-dom';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { version } from '../package.json';
import './index.css';
import App from './App.tsx';

console.log(`web v${version}`);

const STALE_CHUNK_RELOAD_KEY = 'web:stale-chunk-reload';
const reloadOnceForStaleChunk = () => {
  const last = Number(sessionStorage.getItem(STALE_CHUNK_RELOAD_KEY) ?? '0');
  if (Date.now() - last < 10_000) return; // avoid reload loop when the error is real
  sessionStorage.setItem(STALE_CHUNK_RELOAD_KEY, String(Date.now()));
  window.location.reload();
};
window.addEventListener('vite:preloadError', () => reloadOnceForStaleChunk());
window.addEventListener('unhandledrejection', (event) => {
  const msg = String((event.reason as { message?: unknown })?.message ?? event.reason ?? '');
  if (msg.includes('dynamically imported module') || msg.includes('Outdated Optimize Dep')) reloadOnceForStaleChunk();
});

const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      refetchOnWindowFocus: false,
      retry: 1,
    },
  },
});

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <QueryClientProvider client={queryClient}>
      <BrowserRouter>
        <App />
      </BrowserRouter>
    </QueryClientProvider>
  </StrictMode>,
);
