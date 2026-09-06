import type { Metadata } from "next";
import { ContentAdminLayoutClient } from "./content-admin-layout-client";

export const metadata: Metadata = {
  title: {
    default: "内容工坊",
    template: "%s | 钱言AI",
  },
};

export default function ContentAdminLayout({ children }: { children: React.ReactNode }) {
  return <ContentAdminLayoutClient>{children}</ContentAdminLayoutClient>;
}
