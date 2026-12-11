import { getFeedItems } from '@/lib/feed-items';
import type { APIContext } from 'astro';

export async function GET(context: APIContext) {
  const items = await getFeedItems();

  const siteUrl = context.site?.toString() ?? 'https://cocoweb.fr';

  const feed = {
    version: 'https://jsonfeed.org/version/1.1',
    title: 'Cocoweb',
    home_page_url: siteUrl,
    feed_url: new URL('/feed/feed.json', siteUrl).href,
    description: 'Voici mon blog où je poste ma veille technologique.',
    language: 'fr',
    authors: [
      {
        name: 'Corentin Marzin',
        url: new URL('/about/', siteUrl).href,
      },
    ],
    items: items.map(({ item, path, legacyPath }) => {
      return {
        // Keep identifiers already seen by subscribers, even though URLs change.
        id: `${siteUrl}${legacyPath}`,
        url: new URL(path, siteUrl).href,
        title: item.data.title,
        content_text: item.data.description,
        summary: item.data.description,
        date_published: item.data.date.toISOString(),
        tags: item.data.tags,
      };
    }),
  };

  return new Response(JSON.stringify(feed, null, 2), {
    headers: {
      'Content-Type': 'application/feed+json; charset=utf-8',
    },
  });
}
