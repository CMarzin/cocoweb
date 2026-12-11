import { getCollection } from 'astro:content';

export async function getFeedItems() {
  const [posts, articles] = await Promise.all([
    getCollection('blog'),
    getCollection('articles'),
  ]);

  return [
    ...posts.map((item) => ({ item, collection: 'blog' as const })),
    ...articles.map((item) => ({ item, collection: 'articles' as const })),
  ].sort((a, b) => b.item.data.date.valueOf() - a.item.data.date.valueOf())
    .map(({ item, collection }) => {
      const languagePrefix = item.id.startsWith('fr/') ? '/fr' : '';
      const slug = item.id.replace(/^(en|fr)\//, '');
      return {
        item,
        path: `${languagePrefix}/${collection}/${slug}/`,
        legacyPath: `/${collection}/${item.id}/`,
      };
    });
}
