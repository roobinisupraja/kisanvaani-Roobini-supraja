const origin = process.env.KISANVAANI_API_ORIGIN || 'http://127.0.0.1:8000';

export default {
  experimental: { proxyTimeout: 150_000 },
  output: process.env.KISANVAANI_STANDALONE === '1' ? 'standalone' : undefined,
  async rewrites() {
    return ['public/:path*', 'images/:path*', 'assistant', 'voice/:path*', 'escalations/:path*', 'session', 'dashboard']
      .map(path => ({ source: '/api/' + path, destination: new URL('/api/' + path, origin).href }));
  },
};
