import { useState } from "react";
import { ApiError, get, send, type Health, type PackagePage, type SessionInfo } from "./api";
import { ErrorBox, useLoad } from "./common";
import { IntegrationPage } from "./pages/Integration";
import { BomPage } from "./pages/Bom";
import { MembersPage } from "./pages/Members";
import { PackagesPage } from "./pages/Packages";
import { ProductPage } from "./pages/Product";
import { ProjectPage } from "./pages/Project";
import { ProjectsPage } from "./pages/Projects";
import { RevisionPage } from "./pages/Revision";
import { ReviewsPage } from "./pages/Reviews";
import { SchematicPage } from "./pages/Schematic";
import { VModelPage } from "./pages/VModel";
import { VariantPage } from "./pages/Variant";
import { href, useRoute } from "./route";

export function App() {
  const session = useLoad(() => get<SessionInfo>("/session"), "session");
  const [signedOut, setSignedOut] = useState(false);
  const [signOutError, setSignOutError] = useState<Error | null>(null);
  if (signedOut) return <Shell><SignIn text="You are signed out." /></Shell>;
  if (session.loading && !session.data) return <Shell><p className="muted">Loading…</p></Shell>;
  if (session.error instanceof ApiError && session.error.code === "UNAUTHENTICATED")
    return <Shell><SignIn text="You are not signed in." /></Shell>;
  if (session.error) return <Shell><ErrorBox error={session.error} /></Shell>;
  const user = session.data as SessionInfo;
  return (
    <Shell user={user} onSignOut={async () => {
      setSignOutError(null);
      try {
        await send("POST", "/session:logout");
        setSignedOut(true);
      } catch (e) {
        setSignOutError(e as Error);                 // still signed in: say so instead of failing silently
      }
    }}>
      {signOutError && <div className="card"><strong>Sign-out failed.</strong> You are still signed in. <ErrorBox error={signOutError} /></div>}
      <PackagesBanner />
      <Routes />
    </Shell>
  );
}

function Shell({ children, user, onSignOut }: { children: React.ReactNode; user?: SessionInfo; onSignOut?: () => void }) {
  const r = useRoute();
  const inPackages = r.page === "packages";
  const inMembers = r.page === "members";
  const inIntegration = r.page === "integration";
  // "page" only on the list page itself; inside a project, product, variant or design the rail shows the section
  const projectsCurrent = r.page === "projects" ? "page" : inPackages || inMembers || inIntegration ? undefined : "location";
  return (
    <div className="app">
      <nav className="rail" aria-label="Main">
        <a className="brand" href={href.projects()}>PEEP</a>
        <div className="brand-sub">Power Electronics Engineering Platform</div>
        {user && (
          <>
            <a className="nav" href={href.projects()} aria-current={projectsCurrent}>Projects</a>
            <a className="nav" href={href.packages()} aria-current={inPackages ? "page" : undefined}>Knowledge packages</a>
            <a className="nav" href={href.members()} aria-current={inMembers ? "page" : undefined}>Members and roles</a>
            <a className="nav" href={href.integration()} aria-current={inIntegration ? "page" : undefined}>Tools and uploads</a>
            <div className="who">
              <div title={user.auth_mode}>{user.display_name}</div>
              <button className="link" onClick={onSignOut}>Sign out</button>
            </div>
          </>
        )}
      </nav>
      <main>{children}</main>
    </div>
  );
}

function SignIn({ text }: { text: string }) {
  return (
    <div className="card">
      <h2>{text}</h2>
      <p>Open PEEP with the <strong>PEEP</strong> shortcut on your desktop. It signs you in on this computer and opens this page.</p>
    </div>
  );
}

/** Owner rule "Start, but show a warning" (PKG-01): the page says when the shipped knowledge packages are incomplete. */
export function PackagesBanner() {
  const health = useLoad(() => get<Health>("/health"), "health");
  const pkgs = useLoad(() => get<PackagePage>("/packages?limit=200"), "packages-banner");
  const incomplete = health.data?.packages_complete === false || pkgs.data?.shipped_complete === false;
  // "unknown" is not "complete": a failed health check or a null answer gets a neutral note (PR-UI01A-012)
  const unknown = !incomplete && !health.loading && !pkgs.loading && pkgs.data?.shipped_complete !== true
    && (health.error !== null || health.data?.packages_complete == null);
  if (unknown) return <div className="banner note" role="status">The state of the knowledge packages could not be read right now.</div>;
  if (!incomplete) return null;
  return (
    <div className="banner warn" role="alert">
      <strong>Knowledge packages incomplete.</strong> Some packages shipped with PEEP could not be loaded, so some designs
      cannot be built. Ask for the install log or run the reload command (see the install guide).
      {pkgs.data && pkgs.data.shipped_problems.length > 0 && (
        <ul>{pkgs.data.shipped_problems.map((p, i) => <li key={i}>{p.package ?? p.file}: {p.code}: {p.message}</li>)}</ul>
      )}
    </div>
  );
}

function Routes() {
  const r = useRoute();
  switch (r.page) {
    case "projects": return <ProjectsPage />;
    case "project": return <ProjectPage id={r.id} />;
    case "product": return <ProductPage id={r.id} />;
    case "variant": return <VariantPage id={r.id} />;
    // keyed by the design: nothing of the previous design stays on screen or is requested once the address names
    // another (PR-UI02-014)
    case "revision": return <RevisionPage key={r.id} id={r.id} />;
    case "vmodel": return <VModelPage key={r.id} id={r.id} />;
    case "reviews": return <ReviewsPage key={r.id + ":" + (r.subject ?? "")} id={r.id} subject={r.subject} />;
    case "bom": return <BomPage key={r.id} id={r.id} />;
    case "packages": return <PackagesPage />;
    case "members": return <MembersPage />;
    case "schematic": return <SchematicPage key={r.id} id={r.id} />;      // S6-SCH (MOD-09)
    case "integration": return <IntegrationPage />;
    default: return <div className="card"><h2>Page not found</h2><p><a href={href.projects()}>Go to the projects</a></p></div>;
  }
}
