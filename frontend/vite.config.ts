import { defineConfig, loadEnv, type ProxyOptions } from 'vite';

export default defineConfig(({ mode }) => {
  const { NEUROVISION_API_PROXY_TARGET } = loadEnv(mode, '.', 'NEUROVISION_');
  const proxy: Record<string, ProxyOptions> = {
    '/api/v1': {
      target: NEUROVISION_API_PROXY_TARGET || 'http://127.0.0.1:8000',
      changeOrigin: true,
      configure(proxyServer) {
        proxyServer.prependListener('error', (_error, _request, response) => {
          if ('writeHead' in response && !response.headersSent && !response.writableEnded) {
            response.writeHead(502).end();
          }
        });
      },
    },
  };
  return { server: { proxy }, preview: { proxy } };
});
