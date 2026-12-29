import { API_URL } from "@/lib/api";

// The PDF report from the fixes email: readmysite.in/fixes/<id>/report.pdf?t=<signature>.
// It's fetched from the backend, so the link in the email stays on our own domain (mail apps
// trust that more than a link to the hosting provider). The backend checks the signature.

// The free backend can take up to about a minute to wake up after a quiet spell.
export const maxDuration = 60;

export async function GET(request: Request, { params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  const token = new URL(request.url).searchParams.get("t") ?? "";
  let upstream: Response;
  try {
    upstream = await fetch(
      `${API_URL}/api/fixes/${encodeURIComponent(id)}/report.pdf?t=${encodeURIComponent(token)}`,
      { cache: "no-store" },
    );
  } catch {
    return new Response("We couldn't reach ReadMySite just now. Please try again in a minute.", {
      status: 502,
      headers: { "Content-Type": "text/plain; charset=utf-8" },
    });
  }
  if (!upstream.ok) {
    return new Response("This report link isn't valid. Please use the link from your ReadMySite email.", {
      status: upstream.status === 404 ? 404 : 502,
      headers: { "Content-Type": "text/plain; charset=utf-8", "X-Robots-Tag": "noindex" },
    });
  }
  return new Response(upstream.body, {
    headers: {
      "Content-Type": "application/pdf",
      "Content-Disposition": upstream.headers.get("Content-Disposition") ?? 'attachment; filename="ReadMySite-report.pdf"',
      "Cache-Control": "private, no-store",
      "X-Robots-Tag": "noindex",
      "Referrer-Policy": "no-referrer",
    },
  });
}
