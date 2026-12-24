// One presentation of the registered routes and server-owned service-port registry.
import { useMemo, useState } from "react";
import { useRouter } from "@tanstack/react-router";
import { useQuery } from "@tanstack/react-query";

interface Service {
  product: string;
  family: string;
  service: string | null;
  client_endpoint: string;
  canonical_backend_port: number;
}

async function loadRegistry(): Promise<Service[]> {
  const response = await fetch("/api/service-port-registry", { credentials: "same-origin" });
  if (!response.ok) throw new Error("Service registry unavailable");
  const data = await response.json();
  return data.endpoints;
}

export function EndpointRegistryCard() {
  const router = useRouter();
  const registry = useQuery({ queryKey: ["service-port-registry"], queryFn: loadRegistry });
  const [search, setSearch] = useState("");
  const [category, setCategory] = useState("All");
  const rows = useMemo(() => {
    const routes = [
      ...new Set(
        Object.values(router.routesById)
          .filter((route) => route.path)
          .map((route) => route.fullPath)
      ),
    ]
      .sort()
      .map((path) => ({
        name: path,
        address: path,
        kind: path.startsWith("/m/") || path === "/m" ? "Mobile routes" : "Desktop routes",
        configured: "Registered route",
        port: null,
        href: path.includes("$") ? null : path,
      }));
    const services = (registry.data ?? []).map((service) => ({
      name: service.service || service.product,
      address: service.client_endpoint,
      kind: "Declared services",
      configured: service.family + " · health not checked",
      port: service.canonical_backend_port,
      href: /^https?:\/\//i.test(service.client_endpoint) ? service.client_endpoint : null,
    }));
    return [...routes, ...services];
  }, [router, registry.data]);
  const categories = ["All", ...new Set(rows.map((row) => row.kind))];
  const visible = rows.filter(
    (row) =>
      (category === "All" || category === row.kind) &&
      Object.values(row).join(" ").toLowerCase().includes(search.toLowerCase())
  );
  return (
    <section
      aria-label="Endpoint registry"
      className="min-w-0 space-y-2 rounded-md border border-pw-border-subtle bg-pw-surface p-3 text-pw-text-primary"
    >
      <h2 className="text-base font-semibold">Endpoint Registry</h2>
      <p className="text-xs text-pw-text-muted">
        Routes come from the application router; declared services come from the central deployment registry. Neither is
        a live health check.
      </p>
      <div className="flex flex-wrap gap-2">
        <input
          aria-label="Search endpoints"
          className="min-w-0 flex-1 rounded border border-pw-border-subtle bg-pw-canvas px-2 py-1 text-sm"
          value={search}
          onChange={(event) => setSearch(event.target.value)}
          placeholder="Search endpoints"
        />
        <select
          aria-label="Endpoint category"
          className="rounded border border-pw-border-subtle bg-pw-canvas px-2 py-1 text-sm"
          value={category}
          onChange={(event) => setCategory(event.target.value)}
        >
          {categories.map((item) => (
            <option key={item}>{item}</option>
          ))}
        </select>
        <button type="button" className="text-sm underline" onClick={() => registry.refetch()}>
          Refresh
        </button>
      </div>
      {registry.isPending && (
        <p role="status" className="text-xs">
          Loading declared services…
        </p>
      )}
      {registry.isError && (
        <p role="alert" className="text-xs text-pw-danger">
          Service registry unavailable. Application routes remain listed.
        </p>
      )}
      <div className="overflow-x-auto">
        <table className="w-full text-left text-xs">
          <thead>
            <tr>
              {["Endpoint", "Address", "Category", "Configuration", "Actions"].map((label) => (
                <th className="px-2 py-1" key={label}>
                  {label}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {visible.map((row) => (
              <tr className="border-t border-pw-border-subtle" key={row.kind + row.name + row.address}>
                <td className="px-2 py-1 font-medium">{row.name}</td>
                <td className="px-2 py-1 break-all">
                  {row.address}
                  {row.port !== null && <span className="ml-1 text-pw-text-muted">Backend port {row.port}</span>}
                </td>
                <td className="px-2 py-1">{row.kind}</td>
                <td className="px-2 py-1 text-pw-text-muted">{row.configured}</td>
                <td className="px-2 py-1 whitespace-nowrap">
                  <button
                    className="underline"
                    type="button"
                    onClick={() => navigator.clipboard.writeText(row.address)}
                  >
                    Copy
                  </button>
                  {row.href && (
                    <a className="ml-2 underline" href={row.href} target="_blank" rel="noopener noreferrer">
                      Open
                    </a>
                  )}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {!visible.length && <p className="text-sm text-pw-text-muted">No endpoints match this search.</p>}
    </section>
  );
}
