import type { MetadataRoute } from "next";

import { SITE_URL } from "@/lib/site";

/**
 * /robots.txt: every crawler, AI search and training bots included, may read the whole site.
 * Report pages (/check/...) stay readable too, but each one says "noindex" so search engines
 * don't list visitors' reports (see app/check/[id]/page.tsx).
 */
export default function robots(): MetadataRoute.Robots {
  return {
    rules: { userAgent: "*", allow: "/" },
    sitemap: `${SITE_URL}/sitemap.xml`,
  };
}
