import { defineCollection } from 'astro:content';
import { z } from 'astro/zod';
import { glob } from 'astro/loaders';
import { PARTS } from './consts';

// The engineering log. One .mdx file per article under src/content/log. Drafts show in dev only.
const log = defineCollection({
  loader: glob({ pattern: '**/*.mdx', base: './src/content/log' }),
  schema: z.object({
    title: z.string(),
    date: z.coerce.date(),
    summary: z.string().max(220),
    order: z.number().int().positive(),
    part: z.enum(PARTS),
    minutes: z.number().default(4),
    draft: z.boolean().default(false),
  }),
});

export const collections = { log };
