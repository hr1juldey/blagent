import { defineCollection, z } from 'astro:content';
import { glob } from 'astro/loaders';

// The engineering log: articles written in the repo, published from it. One file an article under src/content/log.
const log = defineCollection({
  loader: glob({ pattern: '**/*.mdx', base: './src/content/log' }),
  schema: z.object({
    title: z.string(),
    date: z.coerce.date(),
    summary: z.string(),
    order: z.number(),
    minutes: z.number().default(4),
  }),
});

export const collections = { log };
