import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "IndianOptionsIntelligence",
  description: "Indian index options trading intelligence — Milestone 1 foundation",
};

export default function RootLayout({ children }: Readonly<{ children: React.ReactNode }>) {
  return (
    <html lang="en">
      <body className="antialiased">{children}</body>
    </html>
  );
}
