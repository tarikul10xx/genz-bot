import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { api, buildUrl } from "@shared/routes";

export function useMe() {
  return useQuery({
    queryKey: [api.users.me.path],
    queryFn: async () => {
      const res = await fetch(api.users.me.path, { credentials: "include" });
      if (res.status === 404) return null; // Not logged in or user not found
      if (!res.ok) throw new Error('Failed to fetch user');
      return api.users.me.responses[200].parse(await res.json());
    },
    // Don't retry auth checks endlessly
    retry: false, 
  });
}

export function useUsers() {
  return useQuery({
    queryKey: [api.users.list.path],
    queryFn: async () => {
      const res = await fetch(api.users.list.path, { credentials: "include" });
      if (!res.ok) throw new Error('Failed to fetch users');
      return api.users.list.responses[200].parse(await res.json());
    },
  });
}

export function useUpdateBalance() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async ({ id, ...data }: { id: number; amount: number; type: "deposit" | "withdraw" | "earning" | "purchase"; description?: string }) => {
      const url = buildUrl(api.users.updateBalance.path, { id });
      const res = await fetch(url, {
        method: api.users.updateBalance.method,
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(data),
        credentials: "include",
      });
      if (!res.ok) throw new Error("Failed to update balance");
      return api.users.updateBalance.responses[200].parse(await res.json());
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: [api.users.list.path] });
      queryClient.invalidateQueries({ queryKey: [api.users.me.path] });
    },
  });
}
