import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { useEffect } from "react";
import { BrowserRouter } from "react-router";
import { BASE, REPLAY, keepLinksInside, onReplayChange } from "@/shared/replay";
import { Toaster } from "@/app/ui";

const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      staleTime: 15_000,
      refetchOnWindowFocus: false,
      // Don't retry what won't change: auth, permission, validation and limit errors.
      retry: (count, err) => count < 1 && !(err?.status >= 400 && err?.status < 500),
    },
  },
});

function ReplayRefresh() {
  // In the replay, when the demo moves on (here or on the phone), every screen fetches again.
  useEffect(() => { keepLinksInside(); return onReplayChange(() => queryClient.invalidateQueries()); }, []);
  return null;
}

export function AppProviders({ children }) {
  return (
    <QueryClientProvider client={queryClient}>
      {REPLAY && <ReplayRefresh />}
      <BrowserRouter basename={BASE || undefined}>
        {children}
        <Toaster />
      </BrowserRouter>
    </QueryClientProvider>
  );
}
