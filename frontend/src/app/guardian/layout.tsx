import type { Metadata } from "next";
import { BASE_PATH } from "@/lib/site";

// The guardian phone installs as its own app ("Kavach Guardian") that opens straight to the alarm screen.
export const metadata: Metadata = {
  title: "Kavach Guardian - family scam alarm",
  manifest: `${BASE_PATH}/guardian-manifest.json`,
  appleWebApp: { capable: true, title: "Kavach Guardian", statusBarStyle: "black-translucent" },
};

export default function GuardianLayout({ children }: Readonly<{ children: React.ReactNode }>) {
  return children;
}
