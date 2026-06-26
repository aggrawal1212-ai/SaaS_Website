import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "HEI SaaS Platform",
  description:
    "Multi-tenant Higher Education Institution platform with UGC public self-disclosure compliance.",
};

export default function RootLayout({
  children,
}: Readonly<{ children: React.ReactNode }>) {
  return (
    <html lang="en" suppressHydrationWarning>
      <body className="min-h-screen bg-slate-50 text-slate-900 antialiased" suppressHydrationWarning>
        {children}
      </body>
    </html>
  );
}
