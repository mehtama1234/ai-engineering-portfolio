import '@house/design-kit/tokens.css';
import '@house/design-kit/fonts.css';
import '@house/design-kit/style.css';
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
