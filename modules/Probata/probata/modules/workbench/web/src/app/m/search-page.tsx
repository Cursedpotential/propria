// Mobile and desktop share the canonical SearchContent and backend.
import { SearchContent } from "@/app/search/page";
import { useAppNavigate, useBrowserSearchParams } from "@/lib/router-compat";
import { updateSearchParams, type SearchChanges } from "@/lib/search-model";
import { PageBar } from "@/components/mobile/mobile-ui";

export default function MobileSearchPage() {
  const params = useBrowserSearchParams();
  const navigate = useAppNavigate();
  const go = (changes: SearchChanges, replace: boolean) => {
    const next = updateSearchParams(params, changes);
    const href = `/m/search${next.size ? `?${next}` : ""}`;
    void (replace ? navigate.replace(href) : navigate.push(href));
  };
  return (
    <>
      <PageBar title="Search" />
      <div className="p-3">
        <SearchContent params={params} go={go} embedded />
      </div>
    </>
  );
}
