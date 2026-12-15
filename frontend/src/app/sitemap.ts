import type { MetadataRoute } from "next";

import { getAllGuides } from "@/lib/guides";
import { SITE_URL } from "@/lib/site";

/** /sitemap.xml: the pages we want search engines and AI tools to find. Guides are added
 * automatically from content/guides. */
export default function sitemap(): MetadataRoute.Sitemap {
  const guides = getAllGuides();
  return [
    { url: `${SITE_URL}/`, changeFrequency: "weekly", priority: 1 },
    { url: `${SITE_URL}/guides`, changeFrequency: "weekly", priority: 0.8 },
    ...guides.map((guide) => ({
      url: `${SITE_URL}/guides/${guide.slug}`,
      lastModified: guide.updated,
      changeFrequency: "monthly" as const,
      priority: 0.7,
    })),
    { url: `${SITE_URL}/privacy`, changeFrequency: "yearly", priority: 0.3 },
  ];
}
