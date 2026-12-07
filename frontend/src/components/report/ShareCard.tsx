"use client";

import { useEffect, useState } from "react";

import { logoSvgString } from "@/components/Logo";

/**
 * Shareable score card: a 1200x630 image (the size LinkedIn/WhatsApp previews use),
 * drawn in the browser on a <canvas>. Always the dark brand look, in light or dark mode,
 * so shared cards look the same everywhere. Every shared score advertises AnswerReady.
 */

const WIDTH = 1200;
const HEIGHT = 630;
const STATUS = { good: "#0aac23", warning: "#fbb315", critical: "#dc3c3d" };

function scoreColour(score: number): string {
  return score >= 70 ? STATUS.good : score >= 45 ? STATUS.warning : STATUS.critical;
}

/** The font families next/font registered for our fonts (their real names are generated). */
function fontFamily(variable: string, fallback: string): string {
  const value = getComputedStyle(document.documentElement).getPropertyValue(variable).trim();
  return value || fallback;
}

function loadImage(src: string): Promise<HTMLImageElement> {
  return new Promise((resolve, reject) => {
    const image = new Image();
    image.onload = () => resolve(image);
    image.onerror = reject;
    image.src = src;
  });
}

/** Largest font size (from start down to min) at which every line fits in maxWidth. */
function fitSize(ctx: CanvasRenderingContext2D, lines: string[], weight: string, family: string, start: number, min: number, maxWidth: number): number {
  for (let size = start; size > min; size -= 2) {
    ctx.font = `${weight} ${size}px ${family}`;
    if (lines.every((line) => ctx.measureText(line).width <= maxWidth)) return size;
  }
  return min;
}

/** Split a long name in two at the dot or dash nearest the middle. */
function splitInTwo(text: string): string[] {
  const middle = text.length / 2;
  let best = -1;
  for (let i = 1; i < text.length - 1; i++) {
    if ((text[i] === "." || text[i] === "-") && (best < 0 || Math.abs(i - middle) < Math.abs(best - middle))) best = i;
  }
  return best < 0 ? [text.slice(0, Math.ceil(middle)), text.slice(Math.ceil(middle))] : [text.slice(0, best + 1), text.slice(best + 1)];
}

export async function drawScoreCard(host: string, score: number, grade: string): Promise<HTMLCanvasElement> {
  await document.fonts.ready;
  const display = fontFamily("--font-jakarta", "system-ui, sans-serif");
  const sans = fontFamily("--font-inter", "system-ui, sans-serif");
  const mono = fontFamily("--font-jetbrains", "monospace");

  const canvas = document.createElement("canvas");
  canvas.width = WIDTH;
  canvas.height = HEIGHT;
  const ctx = canvas.getContext("2d")!;

  // Background with warm and mint glows
  ctx.fillStyle = "#0b1017";
  ctx.fillRect(0, 0, WIDTH, HEIGHT);
  const glow = (x: number, y: number, r: number, colour: string) => {
    const g = ctx.createRadialGradient(x, y, 0, x, y, r);
    g.addColorStop(0, colour);
    g.addColorStop(1, "rgba(11,16,23,0)");
    ctx.fillStyle = g;
    ctx.fillRect(0, 0, WIDTH, HEIGHT);
  };
  glow(1050, 80, 520, "rgba(255,122,74,0.30)");
  glow(120, 600, 420, "rgba(125,235,208,0.16)");

  // Robot
  const logo = await loadImage(`data:image/svg+xml;charset=utf-8,${encodeURIComponent(logoSvgString())}`);
  ctx.drawImage(logo, 80, 70, 120, 120);

  // Brand name
  ctx.textBaseline = "alphabetic";
  ctx.font = `800 44px ${display}`;
  ctx.fillStyle = "#e5ebf2";
  ctx.fillText("Answer", 220, 145);
  const answerWidth = ctx.measureText("Answer").width;
  ctx.fillStyle = "#ff7a4a";
  ctx.fillText("Ready", 220 + answerWidth, 145);

  // Website and label
  ctx.fillStyle = "#93a0b3";
  ctx.font = `500 26px ${mono}`;
  ctx.fillText("AI READINESS SCORE", 80, 290);
  // Website name: one line if it fits at a readable size, otherwise two lines.
  ctx.fillStyle = "#ffffff";
  const MAX_NAME_WIDTH = 640;
  let gradeY = 435;
  if (fitSize(ctx, [host], "800", display, 72, 40, MAX_NAME_WIDTH) > 40) {
    ctx.font = `800 ${fitSize(ctx, [host], "800", display, 72, 40, MAX_NAME_WIDTH)}px ${display}`;
    ctx.fillText(host, 80, 375);
  } else {
    const lines = splitInTwo(host);
    const size = fitSize(ctx, lines, "800", display, 52, 26, MAX_NAME_WIDTH);
    ctx.font = `800 ${size}px ${display}`;
    ctx.fillText(lines[0], 80, 345);
    ctx.fillText(lines[1], 80, 345 + size * 1.15);
    gradeY = 345 + size * 1.15 + 58;
  }
  ctx.fillStyle = "#b8c3d1";
  ctx.font = `600 32px ${sans}`;
  ctx.fillText(grade, 80, gradeY);

  // Footer line
  ctx.fillStyle = "#ffffff";
  ctx.font = `800 34px ${display}`;
  ctx.fillText("Be the answer.", 80, 555);
  const lineWidth = ctx.measureText("Be the answer.").width;
  ctx.fillStyle = "#93a0b3";
  ctx.font = `500 26px ${sans}`;
  ctx.fillText("Check your website free at AnswerReady", 80 + lineWidth + 24, 555);

  // Score ring
  const cx = 960;
  const cy = 330;
  const r = 150;
  ctx.lineWidth = 26;
  ctx.lineCap = "round";
  ctx.strokeStyle = "#263244";
  ctx.beginPath();
  ctx.arc(cx, cy, r, 0, Math.PI * 2);
  ctx.stroke();
  ctx.strokeStyle = scoreColour(score);
  ctx.beginPath();
  ctx.arc(cx, cy, r, -Math.PI / 2, -Math.PI / 2 + (Math.PI * 2 * Math.max(score, 1)) / 100);
  ctx.stroke();
  ctx.fillStyle = "#ffffff";
  ctx.textAlign = "center";
  ctx.font = `600 120px ${sans}`;
  ctx.fillText(String(score), cx, cy + 30);
  ctx.fillStyle = "#93a0b3";
  ctx.font = `500 28px ${sans}`;
  ctx.fillText("out of 100", cx, cy + 80);
  ctx.textAlign = "start";

  return canvas;
}

export function ShareCard({ host, score, grade }: { host: string; score: number; grade: string }) {
  const [image, setImage] = useState<string | null>(null);
  const [file, setFile] = useState<File | null>(null);
  const [copied, setCopied] = useState(false);
  const [canShareFiles, setCanShareFiles] = useState(false);

  useEffect(() => {
    let cancelled = false;
    drawScoreCard(host, score, grade).then((canvas) => {
      if (cancelled) return;
      setImage(canvas.toDataURL("image/png"));
      canvas.toBlob((blob) => {
        if (!blob || cancelled) return;
        const png = new File([blob], `answerready-${host}.png`, { type: "image/png" });
        setFile(png);
        setCanShareFiles(Boolean(navigator.canShare?.({ files: [png] })));
      }, "image/png");
    });
    return () => {
      cancelled = true;
    };
  }, [host, score, grade]);

  const shareText = `My website ${host} scored ${score}/100 for AI readiness on AnswerReady. Check yours:`;

  async function copyLink() {
    try {
      await navigator.clipboard.writeText(window.location.href);
      setCopied(true);
      setTimeout(() => setCopied(false), 2000);
    } catch {
      window.prompt("Copy this link:", window.location.href);
    }
  }

  async function shareNative() {
    if (!file) return;
    try {
      await navigator.share({ files: [file], text: shareText, url: window.location.href });
    } catch {
      // the visitor closed the share menu: nothing to do
    }
  }

  const linkedIn = () =>
    `https://www.linkedin.com/sharing/share-offsite/?url=${encodeURIComponent(window.location.href)}`;

  return (
    <section className="grid items-center gap-5 rounded-2xl border border-line bg-panel p-5 md:grid-cols-[minmax(0,22rem)_minmax(0,1fr)]">
      <div className="overflow-hidden rounded-xl border border-line bg-code-bg" style={{ aspectRatio: `${WIDTH} / ${HEIGHT}` }}>
        {image ? (
          // eslint-disable-next-line @next/next/no-img-element -- a generated data: URL, not a site asset
          <img src={image} alt={`Score card: ${host} scored ${score} out of 100 for AI readiness`} className="h-full w-full" />
        ) : (
          <div className="grid h-full place-items-center text-sm text-[#93a0b3]">Drawing your card...</div>
        )}
      </div>
      <div className="flex flex-col gap-3">
        <h3 className="text-lg font-bold">Share your score</h3>
        <p className="text-sm text-muted">
          Download your score card for LinkedIn or WhatsApp, or share the link to this report.
        </p>
        <div className="flex flex-wrap gap-2">
          <a
            href={image ?? undefined}
            download={`answerready-${host}.png`}
            aria-disabled={!image}
            className="rounded-xl bg-accent px-4 py-2 text-sm font-semibold text-on-accent transition hover:bg-accent-strong aria-disabled:pointer-events-none aria-disabled:opacity-60"
          >
            Download image
          </a>
          {canShareFiles && (
            <button type="button" onClick={shareNative} className="rounded-xl border border-line bg-bg px-4 py-2 text-sm font-semibold transition hover:border-accent hover:text-accent">
              Share
            </button>
          )}
          <button type="button" onClick={copyLink} className="rounded-xl border border-line bg-bg px-4 py-2 text-sm font-semibold transition hover:border-accent hover:text-accent">
            {copied ? "Link copied ✓" : "Copy link"}
          </button>
          <button
            type="button"
            onClick={() => window.open(linkedIn(), "_blank", "noopener,noreferrer")}
            className="rounded-xl border border-line bg-bg px-4 py-2 text-sm font-semibold transition hover:border-accent hover:text-accent"
          >
            Share on LinkedIn
          </button>
        </div>
      </div>
    </section>
  );
}
