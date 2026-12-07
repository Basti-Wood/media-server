import type { Metadata, Viewport } from "next";
import "./globals.css";

export const dynamic = "force-dynamic";
export const metadata: Metadata = {
  title: "BastiMedia",
  description: "Deine persönliche Bibliothek für Serien, Anime und Bücher.",
  manifest: "/manifest.webmanifest",
  icons: { icon: "/icon-192.png", apple: "/apple-touch-icon.png" },
  appleWebApp: { capable: true, title: "BastiMedia", statusBarStyle: "black-translucent" },
};

export const viewport: Viewport = {
  themeColor: "#0c1420",
  colorScheme: "dark",
  viewportFit: "cover",
};

export default function Layout({ children }: Readonly<{ children: React.ReactNode }>) {
  return <html lang="de"><body>{children}</body></html>;
}
