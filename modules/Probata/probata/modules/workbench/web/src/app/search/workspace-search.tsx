import { createContext, lazy, Suspense, useContext, useRef, useState, type ReactNode } from "react";
import { Search } from "lucide-react";
import { QueryClientProvider } from "@tanstack/react-query";
import { Dialog, DialogContent, DialogTitle } from "@/components/ui/dialog";
import { AppLink } from "@/lib/router-compat";
import { queryClient } from "@/lib/query-client";
import { updateSearchParams, type SearchScope } from "@/lib/search-model";

const SearchDialogBody = lazy(async () => {
  const { SearchContent } = await import("./page");
  return {
    default: function SearchDialogBody({ scope, close }: { scope: SearchScope; close: () => void }) {
      const [params, setParams] = useState(() => new URLSearchParams({ scope }));
      return (
        <SearchContent
          params={params}
          go={(changes) => setParams((current) => updateSearchParams(current, changes))}
          embedded
          onNavigate={close}
        />
      );
    },
  };
});

const OpenSearch = createContext<((scope: SearchScope, trigger: HTMLElement) => void) | null>(null);

export function WorkspaceSearchProvider({ children }: { children: ReactNode }) {
  const [scope, setScope] = useState<SearchScope | null>(null);
  const triggerRef = useRef<HTMLElement | null>(null);
  const close = () => setScope(null);
  return (
    <OpenSearch.Provider
      value={(scope, trigger) => {
        triggerRef.current = trigger;
        setScope(scope);
      }}
    >
      {children}
      <Dialog
        open={scope !== null}
        onOpenChange={(open) => {
          if (!open) close();
        }}
      >
        <DialogContent
          aria-describedby={undefined}
          className="max-h-[85dvh] max-w-[calc(100%-1rem)] overflow-y-auto sm:max-w-6xl"
          onCloseAutoFocus={(event) => {
            event.preventDefault();
            triggerRef.current?.focus();
          }}
        >
          <DialogTitle>Search workspace</DialogTitle>
          {scope && (
            <QueryClientProvider client={queryClient}>
              <Suspense fallback={<p role="status">Loading search…</p>}>
                <SearchDialogBody scope={scope} close={close} />
              </Suspense>
            </QueryClientProvider>
          )}
        </DialogContent>
      </Dialog>
    </OpenSearch.Provider>
  );
}

export function WorkspaceSearchButton({
  scope = "file_system",
  className,
  children,
}: {
  scope?: SearchScope;
  className?: string;
  children?: ReactNode;
}) {
  const openSearch = useContext(OpenSearch);
  const content = children ?? <Search size={18} aria-hidden="true" />;
  if (!openSearch) {
    return (
      <AppLink className={className} title="Search" aria-label="Search" href={`/search?scope=${scope}`}>
        {content}
      </AppLink>
    );
  }
  return (
    <button
      type="button"
      className={className}
      title="Search"
      aria-label="Search"
      aria-haspopup="dialog"
      onClick={(event) => openSearch(scope, event.currentTarget)}
    >
      {content}
    </button>
  );
}
