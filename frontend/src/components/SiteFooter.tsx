import Link from "next/link";

import { LogoMark } from "@/components/Logo";
import { CONTACT_EMAIL } from "@/lib/site";

export function SiteFooter() {
  return (
    <footer className="mt-auto border-t border-line">
      <div className="mx-auto flex max-w-6xl flex-wrap items-center gap-x-6 gap-y-2 px-5 py-6 text-sm text-muted">
        <span className="inline-flex items-center gap-2">
          <LogoMark size={20} variant="simple" />
          <span>
            ReadMySite · <span className="font-semibold text-ink">Be the answer.</span>
          </span>
        </span>
        <span>Scores measure readiness for AI tools, not rankings.</span>
        <Link href="/privacy" className="ml-auto transition hover:text-ink">
          Privacy
        </Link>
        <a href={`mailto:${CONTACT_EMAIL}`} className="transition hover:text-ink">
          {CONTACT_EMAIL}
        </a>
        <a
          href="https://github.com/Chuda-Mani/answerready"
          className="transition hover:text-ink"
          target="_blank"
          rel="noreferrer"
        >
          Built by Chuda Mani Kakarla
        </a>
      </div>
    </footer>
  );
}
