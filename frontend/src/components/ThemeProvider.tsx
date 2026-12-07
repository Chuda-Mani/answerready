"use client";

import { ThemeProvider as NextThemesProvider } from "next-themes";

/** Light / dark mode: follows the device setting until the visitor picks one (remembered). */
export function ThemeProvider({ children }: { children: React.ReactNode }) {
  return (
    <NextThemesProvider attribute="class" defaultTheme="system" enableSystem disableTransitionOnChange>
      {children}
    </NextThemesProvider>
  );
}
