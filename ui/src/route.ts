// Hash routes (#/…): the API serves only "/" and "/assets/*" (N-117), so the page never needs a server fallback.
import { useEffect, useState } from "react";

export type Route =
  | { page: "projects" }
  | { page: "project"; id: string }
  | { page: "product"; id: string }
  | { page: "variant"; id: string }
  | { page: "revision"; id: string }
  | { page: "vmodel"; id: string }                                  // PH-05 (WT-3): V-model board of a design
  | { page: "reviews"; id: string; subject: string | null }         // PH-05 (WT-3): reviews and sign-off
  | { page: "bom"; id: string }                                     // S6-BOM (A-68): read-only BOM of a design
  | { page: "packages" }
  | { page: "members" }                                             // PH-05 (WT-3, A1): members and roles
  | { page: "schematic"; id: string }                               // S6-SCH: electrical designs of a design
  | { page: "integration" }                                         // S6-INTEG: tools and uploads (read only)
  | { page: "unknown"; hash: string };

const UUID = "[0-9a-fA-F-]{36}";

export function parse(hash: string): Route {
  const h = hash.replace(/^#/, "") || "/";
  if (h === "/" || h === "/projects") return { page: "projects" };
  if (h === "/packages") return { page: "packages" };
  if (h === "/members") return { page: "members" };
  if (h === "/integration") return { page: "integration" };
  const m = new RegExp(`^/(projects|products|variants|revisions)/(${UUID})$`).exec(h);
  if (m) {
    const kind = { projects: "project", products: "product", variants: "variant", revisions: "revision" }[m[1] as
      "projects" | "products" | "variants" | "revisions"] as "project" | "product" | "variant" | "revision";
    return { page: kind, id: m[2] as string };
  }
  const sch = new RegExp(`^/revisions/(${UUID})/schematic$`).exec(h);
  if (sch) return { page: "schematic", id: sch[1] as string };
  const p = new RegExp(`^/revisions/(${UUID})/(vmodel|reviews|bom)(?:/(${UUID}))?$`).exec(h);
  if (p && p[2] === "vmodel" && !p[3]) return { page: "vmodel", id: p[1] as string };
  if (p && p[2] === "bom" && !p[3]) return { page: "bom", id: p[1] as string };
  if (p && p[2] === "reviews") return { page: "reviews", id: p[1] as string, subject: p[3] ?? null };
  return { page: "unknown", hash: h };
}

export const href = {
  projects: () => "#/projects",
  project: (id: string) => `#/projects/${id}`,
  product: (id: string) => `#/products/${id}`,
  variant: (id: string) => `#/variants/${id}`,
  revision: (id: string) => `#/revisions/${id}`,
  vmodel: (id: string) => `#/revisions/${id}/vmodel`,
  reviews: (id: string, subject?: string | null) => `#/revisions/${id}/reviews` + (subject ? "/" + subject : ""),
  bom: (id: string) => `#/revisions/${id}/bom`,
  packages: () => "#/packages",
  members: () => "#/members",
  schematic: (id: string) => `#/revisions/${id}/schematic`,
  integration: () => "#/integration",
};

export function useRoute(): Route {
  const [route, setRoute] = useState(() => parse(window.location.hash));
  useEffect(() => {
    const on = () => setRoute(parse(window.location.hash));
    window.addEventListener("hashchange", on);
    return () => window.removeEventListener("hashchange", on);
  }, []);
  return route;
}
