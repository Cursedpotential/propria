// One presentation of the registered routes and server-owned service-port registry.
import { useMemo, useState } from "react";
import { useRouter } from "@tanstack/react-router";
import { useQuery } from "@tanstack/react-query";

interface Service {
  product: string;
  family: string;
  service: string | null;
  client_endpoint: string | null;
  canonical_backend_port: number;
  allocation_status?: string;
}

interface ObservationSource {
  source: string;
  status: string;
  as_of?: string | null;
  detail?: string | null;
}

interface ObservedEndpoint {
  id: string;
  name: string;
  address?: string | null;
  visibility: "private" | "internal" | "public" | "unknown";
  kind: "ingress" | "listener" | "service" | "application" | "connector";
  source: string;
  status: string;
  health: string;
  as_of?: string | null;
  backend_port?: number | null;
  details?: string | null;
}

interface Registry {
  endpoints: Service[];
  observed?: {
    as_of: string;
    sources: ObservationSource[];
    endpoints: ObservedEndpoint[];
  };
}

interface Row {
  id: string;
  name: string;
  address: string | null;
  category: string;
  kind: string;
  visibility: string;
  source: string;
  status: string;
  health: string;
  asOf: string | null;
  details: string;
  port: number | null;
  href: string | null;
}

async function loadRegistry(): Promise<Registry> {
  const response = await fetch("/api/service-port-registry", { credentials: "same-origin" });
  if (!response.ok) throw new Error("Service registry unavailable");
  return response.json();
}

/** Browser navigation is offered only for an observed HTTPS ingress, not internal inventory addresses. */
function observedIngressHref(endpoint: ObservedEndpoint): string | null {
  if (
    endpoint.kind !== "ingress" ||
    (endpoint.visibility !== "public" && endpoint.visibility !== "private") ||
    !endpoint.address
  ) {
    return null;
  }
  try {
    const url = new URL(endpoint.address);
    if (
      url.protocol !== "https:" ||
      url.username ||
      url.password ||
      !url.hostname.includes(".") ||
      /^\d+(\.\d+){3}$/.test(url.hostname) ||
      url.hostname.startsWith("[")
    ) {
      return null;
    }
    return endpoint.address;
  } catch {
    return null;
  }
}

function readableStatus(value: string): string {
  return value.replace(/_/g, " ");
}

function ObservationTime({ value }: { value?: string | null }) {
  if (!value) return <span>Unknown</span>;
  return <time dateTime={value}>{value}</time>;
}

export function EndpointRegistryCard() {
  const router = useRouter();
  const registry = useQuery({ queryKey: ["service-port-registry"], queryFn: loadRegistry });
  const [search, setSearch] = useState("");
  const [category, setCategory] = useState("All");
  const [copyStatus, setCopyStatus] = useState("");
  const observed = registry.data?.observed;
  const rows = useMemo<Row[]>(() => {
    const routes = [
      ...new Set(
        Object.values(router.routesById)
          .filter((route) => route.path)
          .map((route) => route.fullPath)
      ),
    ]
      .sort()
      .map((path) => ({
        id: "route:" + path,
        name: path,
        address: path,
        category: path.startsWith("/m/") || path === "/m" ? "Mobile routes" : "Desktop routes",
        kind: "Application route",
        visibility: "Application",
        source: "Application router",
        status: "Registered",
        health: "Not checked",
        asOf: null,
        details: "",
        port: null,
        href: path.includes("$") ? null : path,
      }));
    const services = (registry.data?.endpoints ?? []).map((service) => ({
      id: ["allocation", service.product, service.family, service.service, service.client_endpoint].join(":"),
      name: service.service || service.product,
      address: service.client_endpoint,
      category: "Declared allocations",
      kind: service.family,
      visibility: "Not observed",
      source: "Central deployment registry",
      status: readableStatus(service.allocation_status || "Declared"),
      health: "Not checked",
      asOf: null,
      details: service.product,
      port: service.canonical_backend_port,
      href: null,
    }));
    const fleet = (observed?.endpoints ?? []).map((endpoint) => ({
      id: "observed:" + endpoint.source + ":" + endpoint.id,
      name: endpoint.name,
      address: endpoint.address ?? null,
      category: "Observed fleet",
      kind: readableStatus(endpoint.kind),
      visibility: readableStatus(endpoint.visibility),
      source: endpoint.source,
      status: readableStatus(endpoint.status),
      health: readableStatus(endpoint.health),
      asOf: endpoint.as_of ?? null,
      details: endpoint.details ?? "",
      port: endpoint.backend_port ?? null,
      href: observedIngressHref(endpoint),
    }));
    return [...routes, ...services, ...fleet];
  }, [router, registry.data, observed]);
  const sections = ["Desktop routes", "Mobile routes", "Declared allocations", "Observed fleet"];
  const categories = ["All", ...sections];
  const visible = rows.filter(
    (row) =>
      (category === "All" || category === row.category) &&
      Object.values(row).join(" ").toLowerCase().includes(search.toLowerCase())
  );
  async function copyAddress(address: string) {
    try {
      await navigator.clipboard.writeText(address);
      setCopyStatus("Address copied.");
    } catch {
      setCopyStatus("Could not copy address. Select the address text to copy manually.");
    }
  }
  return (
    <section
      aria-label="Endpoint registry"
      className="min-w-0 space-y-2 rounded-md border border-pw-border-subtle bg-pw-surface p-3 text-pw-text-primary"
    >
      <h2 className="text-base font-semibold">Endpoint Registry</h2>
      <p className="text-xs text-pw-text-muted">
        Application routes, declared port allocations, and observed fleet inventory are separate. Registration,
        configuration and approval do not establish current health.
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
          Loading service registry.
        </p>
      )}
      {registry.isError && (
        <p role="alert" className="text-xs text-pw-danger">
          Service registry unavailable. Application routes remain listed.
          {registry.data && " Previously retrieved inventory is shown with its recorded observation times."}
        </p>
      )}
      {copyStatus && (
        <p role="status" className="text-xs">
          {copyStatus}
        </p>
      )}
      <div className="space-y-1 text-xs text-pw-text-muted" aria-label="Fleet inventory coverage">
        <p className="font-medium text-pw-text-primary">Fleet inventory coverage</p>
        {!observed ? (
          <p>Fleet observations unavailable. Coverage and current health are unknown.</p>
        ) : (
          <>
            <p>
              Inventory as of <ObservationTime value={observed.as_of} />. Sources report their own coverage and status.
            </p>
            {observed.sources.length ? (
              <ul className="space-y-1">
                {observed.sources.map((source) => (
                  <li key={source.source}>
                    <span className="font-medium">{source.source}</span>: {readableStatus(source.status)};{" "}
                    <ObservationTime value={source.as_of} />
                    {source.detail && <span> ({source.detail})</span>}
                  </li>
                ))}
              </ul>
            ) : (
              <p>No observation sources reported. Coverage is unknown.</p>
            )}
          </>
        )}
      </div>
      <div className="space-y-2">
        {sections
          .filter((section) => category === "All" || category === section)
          .map((section) => {
            const sectionRows = visible.filter((row) => row.category === section);
            const total = rows.filter((row) => row.category === section).length;
            return (
              <details key={section} open className="min-w-0 rounded border border-pw-border-subtle">
                <summary className="cursor-pointer px-2 py-1 text-xs font-semibold">
                  {section} ({sectionRows.length} of {total})
                </summary>
                <div className="overflow-x-auto">
                  <table className="w-full text-left text-xs">
                    <thead>
                      <tr>
                        {[
                          "Endpoint",
                          "Address",
                          "Type / visibility",
                          "Source / status",
                          "Health",
                          "Observed at",
                          "Actions",
                        ].map((label) => (
                          <th className="px-2 py-1" key={label}>
                            {label}
                          </th>
                        ))}
                      </tr>
                    </thead>
                    <tbody>
                      {sectionRows.map((row) => (
                        <tr className="border-t border-pw-border-subtle align-top" key={row.id}>
                          <td className="px-2 py-1 font-medium">
                            {row.name}
                            {row.details && (
                              <span className="block break-words font-normal text-pw-text-muted">{row.details}</span>
                            )}
                          </td>
                          <td className="px-2 py-1 break-all">
                            {row.address || "Not reported"}
                            {row.port !== null && (
                              <span className="block text-pw-text-muted">Backend port {row.port}</span>
                            )}
                          </td>
                          <td className="px-2 py-1">
                            {row.kind}
                            <span className="block text-pw-text-muted">{row.visibility}</span>
                          </td>
                          <td className="px-2 py-1">
                            {row.source}
                            <span className="block text-pw-text-muted">{row.status}</span>
                          </td>
                          <td className="px-2 py-1">{row.health}</td>
                          <td className="px-2 py-1">
                            {row.category === "Observed fleet" ? <ObservationTime value={row.asOf} /> : "Not observed"}
                          </td>
                          <td className="px-2 py-1 whitespace-nowrap">
                            {row.address && (
                              <button
                                className="underline"
                                type="button"
                                onClick={() => void copyAddress(row.address!)}
                              >
                                Copy
                              </button>
                            )}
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
                {!sectionRows.length && (
                  <p className="px-2 py-1 text-xs text-pw-text-muted">
                    {total ? "No matching endpoints." : "No endpoints reported."}
                  </p>
                )}
              </details>
            );
          })}
      </div>
    </section>
  );
}
