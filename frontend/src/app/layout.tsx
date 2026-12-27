import type { Metadata, Viewport } from "next";
import { ServiceWorker } from "@/components/ServiceWorker";
import { BASE_PATH } from "@/lib/site";
import "./globals.css";

export const metadata: Metadata = {
  title: "Kavach AI कवच - a live guardian against phone fraud",
  description: "Kavach listens during the call, warns you in your language, alerts your family and drafts the 1930 complaint - browser-only copy with the instant keyword rules.",
  manifest: `${BASE_PATH}/manifest.json`,
  icons: { icon: `${BASE_PATH}/icon-192.png`, apple: `${BASE_PATH}/apple-touch-icon.png` },
  appleWebApp: { capable: true, title: "Kavach", statusBarStyle: "black-translucent" },
  formatDetection: { telephone: false },
};

export const viewport: Viewport = { themeColor: "#030712", width: "device-width", initialScale: 1, viewportFit: "cover" };

export default function RootLayout({ children }: Readonly<{ children: React.ReactNode }>) {
  return (
    <html lang="en">
      <body className="bg-gray-950 text-gray-100 antialiased">
        <ServiceWorker />
        {children}
      </body>
    </html>
  );
}
