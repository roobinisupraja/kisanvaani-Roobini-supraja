const origin = process.env.KISANVAANI_API_ORIGIN || 'http://127.0.0.1:8000';

export default {
  async rewrites() {
    return [{ source: '/api/images/:path*', destination: new URL('/api/images/:path*', origin).href }];
  },
};
