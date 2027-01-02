import { getCollection, type CollectionEntry } from 'astro:content';

export type Post = CollectionEntry<'log'>;

/** Published articles in reading order. Drafts are included only by `pnpm dev`. */
export async function getPosts(): Promise<Post[]> {
  const posts = await getCollection('log', ({ data }) => import.meta.env.DEV || !data.draft);
  const seen = new Set<number>();
  for (const { data } of posts) {
    if (seen.has(data.order)) throw new Error(`Two log articles have order ${data.order}`);
    seen.add(data.order);
  }
  return posts.sort((a, b) => a.data.order - b.data.order);
}

export const pad = (n: number) => String(n).padStart(2, '0');
