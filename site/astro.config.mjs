// @ts-check
import { defineConfig } from 'astro/config';
import mdx from '@astrojs/mdx';
import sitemap from '@astrojs/sitemap';

// Set SITE_URL in the host's build settings. The fallback is a placeholder, not a real address.
const site = process.env.SITE_URL ?? 'https://example.com';

export default defineConfig({
  site,
  base: '/',
  integrations: [mdx(), sitemap()],
  prefetch: { prefetchAll: true, defaultStrategy: 'hover' },
  markdown: { shikiConfig: { theme: 'github-dark' } },
});
