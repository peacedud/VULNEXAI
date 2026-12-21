"use client";
import dynamic from "next/dynamic";
import Home from "@/components/Home";
import { usePathname } from "next/navigation";
import { Auth, Reference, Programs } from "@/components/Public";
const Workspace = dynamic(() => import("@/components/Workspace"), {
  loading: () => <div className="wrap skeleton">Loading workspace…</div>,
});
export default function Page() {
  const path = usePathname();
  if (path === "/login" || path === "/register")
    return <Auth key={path} register={path === "/register"} />;
  if (path === "/docs" || path === "/terms")
    return <Reference terms={path === "/terms"} />;
  if (path === "/programs") return <Programs />;
  if (path === "/app" || path.startsWith("/app/"))
    return <Workspace key={path} path={path} />;
  return <Home />;
}
