import type { MetadataRoute } from "next";

import { SITE_URL } from "@/lib/site";

/** /sitemap.xml: the pages we want search engines and AI tools to find. Add new pages here. */
export default function sitemap(): MetadataRoute.Sitemap {
  return [
    { url: `${SITE_URL}/`, changeFrequency: "weekly", priority: 1 },
    { url: `${SITE_URL}/privacy`, changeFrequency: "yearly", priority: 0.3 },
  ];
}
