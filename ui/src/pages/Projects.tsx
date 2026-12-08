import { getAll, send, type Project } from "../api";
import { CreateForm, ErrorBox, useLoad } from "../common";
import { href } from "../route";

export function ProjectsPage() {
  const list = useLoad(() => getAll<Project>("/projects"), "projects");
  return (
    <section>
      <h1>Projects</h1>
      <ErrorBox error={list.error} />
      {list.data && list.data.length === 0 && <p className="muted">No projects yet. Create the first one below.</p>}
      {list.data && list.data.length > 0 && (
        <div className="hscroll"><table className="list">
          <thead><tr><th>Code</th><th>Name</th></tr></thead>
          <tbody>
            {list.data.map((p) => (
              <tr key={p.project_id}><td><a href={href.project(p.project_id)}>{p.project_code}</a></td><td>{p.name}</td></tr>
            ))}
          </tbody>
        </table></div>
      )}
      <CreateForm title="New project" onDone={list.reload}
        fields={[{ name: "project_code", label: "Project code", hint: "e.g. P-2026-01" }, { name: "name", label: "Name" }]}
        submit={(v) => send("POST", "/projects", { body: { project_code: v.project_code, name: v.name } })} />
    </section>
  );
}
