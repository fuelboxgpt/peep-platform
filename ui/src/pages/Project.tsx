import { get, getAll, send, type Product, type Project } from "../api";
import { CreateForm, Crumbs, ErrorBox, useLoad } from "../common";
import { href } from "../route";

export function ProjectPage({ id }: { id: string }) {
  const project = useLoad(() => get<Project>(`/projects/${id}`), "project:" + id);
  const products = useLoad(() => getAll<Product>(`/products?project_id=${id}`), "products:" + id);
  return (
    <section>
      <Crumbs><a href={href.projects()}>Projects</a></Crumbs>
      <ErrorBox error={project.error} />
      {project.data && <h1>{project.data.project_code} <span className="muted">{project.data.name}</span></h1>}
      <h2>Products</h2>
      <ErrorBox error={products.error} />
      {products.data && products.data.length === 0 && <p className="muted">No products in this project yet.</p>}
      {products.data && products.data.length > 0 && (
        <div className="hscroll"><table className="list">
          <thead><tr><th>Code</th><th>Name</th></tr></thead>
          <tbody>
            {products.data.map((p) => (
              <tr key={p.product_id}><td><a href={href.product(p.product_id)}>{p.product_code}</a></td><td>{p.name}</td></tr>
            ))}
          </tbody>
        </table></div>
      )}
      {project.data && (
        <CreateForm title="New product" onDone={products.reload}
          fields={[{ name: "product_code", label: "Product code", hint: "e.g. INV-30K" }, { name: "name", label: "Name" }]}
          submit={(v) => send("POST", "/products", { body: { project_id: id, product_code: v.product_code, name: v.name } })} />
      )}
    </section>
  );
}
