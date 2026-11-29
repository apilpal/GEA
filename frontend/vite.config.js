// Vite configuration with proxy for API calls
import { defineConfig, loadEnv } from 'vite';
import path from 'path';
import fs from 'fs';

const componentStylesPlugin = {
  name: 'copy-component-styles',
  generateBundle() {
    const stylesDir = path.resolve(__dirname, 'styles/components');

    for (const file of fs.readdirSync(stylesDir)) {
      if (!file.endsWith('.css')) continue;

      this.emitFile({
        type: 'asset',
        fileName: `styles/components/${file}`,
        source: fs.readFileSync(path.join(stylesDir, file))
      });
    }
  }
};

export default defineConfig(({ mode }) => {
  const env = loadEnv(mode, process.cwd(), '');

  if (
    mode === 'production' &&
    env.VITE_ENABLE_LOGIN_BYPASS?.trim().toLowerCase() === 'true'
  ) {
    throw new Error(
      'VITE_ENABLE_LOGIN_BYPASS must not be enabled in production builds'
    );
  }

  return {
  sourcemap: true,
  resolve: {
    alias: {
      '@': path.resolve(__dirname, 'src')
    }
  },
  plugins: [componentStylesPlugin],
  build: {
    sourcemap: true
  },
  server: {
    proxy: {
      '/api': {
        target: process.env.API_TARGET || "http://127.0.0.1:8000",
        changeOrigin: true,
        secure: false
      }
    }
  }
  };
});
