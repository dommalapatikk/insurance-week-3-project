import type { Metadata } from "next";
import type { ReactNode } from "react";

import "./globals.css";

export const metadata: Metadata = {
  title: "Week 3 Project | Guided Swiss health insurance comparison",
  description:
    "Compare Swiss basic health insurance premiums by location, franchise and insurance model. No sign-up required.",
};

export default function RootLayout({ children }: { children: ReactNode }) {
  return (
    <html lang="en">
      <body>{children}</body>
    </html>
  );
}
