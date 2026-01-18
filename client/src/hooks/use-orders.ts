import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { api, buildUrl } from "@shared/routes";
import { z } from "zod";

export function useOrders(status?: "pending" | "approved" | "rejected") {
  return useQuery({
    queryKey: [api.orders.list.path, status],
    queryFn: async () => {
      // Build URL with query params
      const url = new URL(api.orders.list.path, window.location.origin);
      if (status) url.searchParams.append("status", status);
      
      const res = await fetch(url.toString(), { credentials: "include" });
      if (!res.ok) throw new Error('Failed to fetch orders');
      return api.orders.list.responses[200].parse(await res.json());
    },
  });
}

export function useCreateOrder() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (data: z.infer<typeof api.orders.create.input>) => {
      const res = await fetch(api.orders.create.path, {
        method: api.orders.create.method,
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(data),
        credentials: "include",
      });
      if (!res.ok) {
        if (res.status === 400) {
          const error = await res.json();
          throw new Error(error.message);
        }
        throw new Error('Failed to create order');
      }
      return api.orders.create.responses[201].parse(await res.json());
    },
    onSuccess: () => queryClient.invalidateQueries({ queryKey: [api.orders.list.path] }),
  });
}

export function useRespondOrder() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async ({ id, status, adminResponse }: { id: number, status: "approved" | "rejected", adminResponse?: string }) => {
      const url = buildUrl(api.orders.respond.path, { id });
      const res = await fetch(url, {
        method: api.orders.respond.method,
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ status, adminResponse }),
        credentials: "include",
      });
      if (!res.ok) throw new Error('Failed to respond to order');
      return api.orders.respond.responses[200].parse(await res.json());
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: [api.orders.list.path] });
      queryClient.invalidateQueries({ queryKey: [api.users.list.path] }); // User balance might update
    },
  });
}
