import rss from '@astrojs/rss';
import type { APIContext } from 'astro';
import { getPosts } from '../lib/log';

export async function GET(context: APIContext) {
  const posts = await getPosts();
  return rss({
    title: 'Hitch engineering log',
    description: 'How Hitch was made, one problem at a time.',
    site: context.site ?? 'https://example.com',
    items: posts.map((p) => ({ title: p.data.title, description: p.data.summary, pubDate: p.data.date, link: `/log/${p.id}/` })),
  });
}
