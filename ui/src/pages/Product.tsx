import { get, getAll, send, type Product, type Project, type Variant } from "../api";
import { CreateForm, Crumbs, ErrorBox, useLoad } from "../common";
import { href } from "../route";

export function ProductPage({ id }: { id: string }) {
  const product = useLoad(() => get<Product>(`/products/${id}`), "product:" + id);
  const pid = product.data?.project_id;
  const project = useLoad(() => (pid ? get<Project>(`/projects/${pid}`) : Promise.resolve(null)), "project-of:" + (pid ?? ""));
  const variants = useLoad(() => getAll<Variant>(`/products/${id}/variants`), "variants:" + id);
  return (
    <section>
      <Crumbs>
        <a href={href.projects()}>Projects</a>
        {project.data && <a href={href.project(project.data.project_id)}>{project.data.project_code}</a>}
      </Crumbs>
      <ErrorBox error={product.error} />
      {product.data && <h1>{product.data.product_code} <span className="muted">{product.data.name}</span></h1>}
      <h2>Variants</h2>
      <ErrorBox error={variants.error} />
      {variants.data && variants.data.length === 0 && <p className="muted">No variants yet.</p>}
      {variants.data && variants.data.length > 0 && (
        <ul className="plain">
          {variants.data.map((v) => <li key={v.variant_id}><a href={href.variant(v.variant_id)}>{v.variant_code}</a></li>)}
        </ul>
      )}
      {product.data && (
        <CreateForm title="New variant" onDone={variants.reload}
          fields={[{ name: "variant_code", label: "Variant code", hint: "e.g. V1" }]}
          submit={(v) => send("POST", `/products/${id}/variants`, { body: { variant_code: v.variant_code } })} />
      )}
    </section>
  );
}
