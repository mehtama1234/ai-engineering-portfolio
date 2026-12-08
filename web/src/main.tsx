import '@mehtama1234/signal-desk-ui/tokens.css';
import '@mehtama1234/signal-desk-ui/fonts.css';
import '@mehtama1234/signal-desk-ui/style.css';
import './styles/studio.css';

import { StrictMode } from 'react';
import { createRoot } from 'react-dom/client';
import { App } from './App';

const rootEl = document.getElementById('root');
if (!rootEl) {
  throw new Error('Root element #root not found');
}

createRoot(rootEl).render(
  <StrictMode>
    <App />
  </StrictMode>,
);
