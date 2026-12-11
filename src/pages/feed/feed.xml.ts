import rss from '@astrojs/rss';
import { getFeedItems } from '@/lib/feed-items';
import type { APIContext } from 'astro';

export async function GET(context: APIContext) {
  const items = await getFeedItems();

  const site = context.site ?? 'https://cocoweb.fr';

  return rss({
    title: 'Cocoweb',
    description: 'Voici mon blog où je poste ma veille technologique.',
    site,
    items: items.map(({ item, path, legacyPath }) => {
      // Preserve the deployed GUID value, but it no longer points at a page.
      const legacyGuid = new URL(legacyPath, site).href.replaceAll('&', '&amp;');
      return {
        title: item.data.title,
        pubDate: item.data.date,
        description: item.data.description,
        link: new URL(path, site).href,
        customData: `<guid isPermaLink="false">${legacyGuid}</guid>`,
        categories: item.data.tags,
      };
    }),
    customData: `<language>fr</language>`,
  });
}
