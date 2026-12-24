import { EndpointRegistryCard } from "@/components/endpoint-registry/EndpointRegistryCard";
import { PageBar } from "@/components/mobile/mobile-ui";

export default function MobileEndpointsPage() {
  return (
    <>
      <PageBar title="Endpoint Registry" back="/m" />
      <div className="p-2">
        <EndpointRegistryCard />
      </div>
    </>
  );
}
