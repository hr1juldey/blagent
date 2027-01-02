// pnpm new-post "Title of the article"
import { readdirSync, writeFileSync } from 'node:fs';

const title = process.argv.slice(2).join(' ').trim();
if (!title) { console.error('Usage: pnpm new-post "Title"'); process.exit(1); }
const dir = new URL('../src/content/log/', import.meta.url);
const order = Math.max(0, ...readdirSync(dir).map((f) => parseInt(f, 10) || 0)) + 1;
const slug = title.toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/^-|-$/g, '');
const name = `${String(order).padStart(2, '0')}-${slug}.mdx`;
const body = `---
title: ${JSON.stringify(title)}
summary: 'One sentence: the problem this article solves.'
order: ${order}
part: 'Reading a photograph'
date: ${new Date().toISOString().slice(0, 10)}
minutes: 4
draft: true
---

## The problem

## What we tried

## What worked, with its number

## Where it still breaks
`;
writeFileSync(new URL(name, dir), body, { flag: 'wx' });
console.log('src/content/log/' + name);
