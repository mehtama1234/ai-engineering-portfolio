import { resolve } from 'node:path';
import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';

// Design kit checkout: set DESIGN_KIT_PATH, or check it out at web/vendor/design-kit (gitignored).
const SD_PATH = process.env.DESIGN_KIT_PATH || resolve(__dirname, 'vendor/design-kit');

const PKG = '@house/design-kit';

export default defineConfig({
  base: './',
  plugins: [react()],
  resolve: {
    dedupe: ['react', 'react-dom'],
    alias: [
      { find: 'react/jsx-runtime', replacement: resolve(__dirname, 'node_modules/react/jsx-runtime') },
      { find: 'react/jsx-dev-runtime', replacement: resolve(__dirname, 'node_modules/react/jsx-dev-runtime') },
      { find: /^react$/, replacement: resolve(__dirname, 'node_modules/react') },
      { find: /^react-dom$/, replacement: resolve(__dirname, 'node_modules/react-dom') },
      { find: 'react-dom/client', replacement: resolve(__dirname, 'node_modules/react-dom/client') },
      { find: `${PKG}/tokens.css`, replacement: resolve(SD_PATH, 'src/tokens.css') },
      { find: `${PKG}/fonts.css`, replacement: resolve(SD_PATH, 'src/fonts.css') },
      { find: `${PKG}/style.css`, replacement: resolve(SD_PATH, 'src/base.css') },
      {
        find: new RegExp(`^${PKG.replace('/', '\\/')}\\/boards\\/CnUnit$`),
        replacement: resolve(SD_PATH, 'src/boards/CnUnit.tsx'),
      },
      {
        find: new RegExp(`^${PKG.replace('/', '\\/')}\\/boards\\/reexports\\/([\\w.-]+)$`),
        replacement: `${resolve(SD_PATH, 'src/boards/reexports')}/$1`,
      },
      {
        find: new RegExp(`^${PKG.replace('/', '\\/')}\\/boards\\/([\\w.-]+)$`),
        replacement: `${resolve(SD_PATH, 'src/boards')}/$1`,
      },
      {
        find: new RegExp(`^${PKG.replace('/', '\\/')}\\/boards$`),
        replacement: resolve(SD_PATH, 'src/boards/index.ts'),
      },
      {
        find: new RegExp(`^${PKG.replace('/', '\\/')}\\/charts$`),
        replacement: resolve(SD_PATH, 'src/charts/index.ts'),
      },
      {
        find: new RegExp(`^${PKG.replace('/', '\\/')}\\/flow\\/([\\w.-]+)$`),
        replacement: `${resolve(SD_PATH, 'src/flow')}/$1`,
      },
      {
        find: new RegExp(`^${PKG.replace('/', '\\/')}\\/flow$`),
        replacement: resolve(SD_PATH, 'src/flow/index.ts'),
      },
      {
        find: new RegExp(`^${PKG.replace('/', '\\/')}\\/story$`),
        replacement: resolve(SD_PATH, 'src/story/index.ts'),
      },
      {
        find: new RegExp(`^${PKG.replace('/', '\\/')}\\/agent$`),
        replacement: resolve(SD_PATH, 'src/agent/index.ts'),
      },
      {
        find: new RegExp(`^${PKG.replace('/', '\\/')}\\/words$`),
        replacement: resolve(SD_PATH, 'src/words.ts'),
      },
      {
        find: new RegExp(`^${PKG.replace('/', '\\/')}$`),
        replacement: resolve(SD_PATH, 'src/core.ts'),
      },
    ],
  },
  server: {
    fs: {
      allow: [resolve(__dirname, '..'), SD_PATH],
    },
  },
  build: {
    // Built only for private use: never into site/, which is published (scripts/check_no_studio.py).
    outDir: 'dist',
    emptyOutDir: true,
    sourcemap: false,
    target: 'es2022',
  },
});
