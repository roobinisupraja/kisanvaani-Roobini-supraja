const origin = process.env.KISANVAANI_API_ORIGIN || 'http://127.0.0.1:8000';

export default {
  async rewrites() {
    return ['images/:path*', 'assistant', 'voice/:path*', 'escalations/:path*', 'session', 'dashboard']
      .map(path => ({ source: '/api/' + path, destination: new URL('/api/' + path, origin).href }));
  },
};
