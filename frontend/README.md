# AnswerReady frontend

Next.js 16 (App Router) + Tailwind CSS 4. Light and dark mode via next-themes.

```bash
cd frontend
npm install
npm run dev     # http://localhost:3000
npm run lint    # code style checks
npm run build   # production build (what CI runs)
```

- Colours and fonts (design tokens): `src/app/globals.css`
- Logo: `src/components/Logo.tsx` (browser-tab icon: `src/app/icon.svg`)
- Next.js docs for this exact version: `node_modules/next/dist/docs/` (see `AGENTS.md`)
