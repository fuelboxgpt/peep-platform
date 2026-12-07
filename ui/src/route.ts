// Hash routes (#/…): the API serves only "/" and "/assets/*" (N-117), so the page never needs a server fallback.
import { useEffect, useState } from "react";

export type Route =
  | { page: "projects" }
  | { page: "project"; id: string }
  | { page: "product"; id: string }
  | { page: "variant"; id: string }
  | { page: "revision"; id: string }
  | { page: "packages" }
  | { page: "unknown"; hash: string };

const UUID = "[0-9a-fA-F-]{36}";

export function parse(hash: string): Route {
  const h = hash.replace(/^#/, "") || "/";
  if (h === "/" || h === "/projects") return { page: "projects" };
  if (h === "/packages") return { page: "packages" };
  const m = new RegExp(`^/(projects|products|variants|revisions)/(${UUID})$`).exec(h);
  if (m) {
    const kind = { projects: "project", products: "product", variants: "variant", revisions: "revision" }[m[1] as
      "projects" | "products" | "variants" | "revisions"] as "project" | "product" | "variant" | "revision";
    return { page: kind, id: m[2] as string };
  }
  return { page: "unknown", hash: h };
}

export const href = {
  projects: () => "#/projects",
  project: (id: string) => `#/projects/${id}`,
  product: (id: string) => `#/products/${id}`,
  variant: (id: string) => `#/variants/${id}`,
  revision: (id: string) => `#/revisions/${id}`,
  packages: () => "#/packages",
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
