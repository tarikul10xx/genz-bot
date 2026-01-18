import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { api } from "@shared/routes";
import { z } from "zod";

export function useShopProducts() {
  return useQuery({
    queryKey: [api.shop.products.path],
    queryFn: async () => {
      const res = await fetch(api.shop.products.path, { credentials: "include" });
      if (!res.ok) throw new Error('Failed to fetch products');
      return api.shop.products.responses[200].parse(await res.json());
    },
  });
}

export function useBuyProduct() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (data: z.infer<typeof api.shop.buy.input>) => {
      const res = await fetch(api.shop.buy.path, {
        method: api.shop.buy.method,
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(data),
        credentials: "include",
      });
      
      const json = await res.json();
      
      if (!res.ok) {
        throw new Error(json.message || 'Failed to purchase');
      }
      return api.shop.buy.responses[200].parse(json);
    },
    onSuccess: () => {
      // Invalidate balance queries as it will decrease
      queryClient.invalidateQueries({ queryKey: [api.users.me.path] });
      queryClient.invalidateQueries({ queryKey: [api.shop.products.path] });
    },
  });
}

export function useAdminStats() {
  return useQuery({
    queryKey: [api.stats.get.path],
    queryFn: async () => {
      const res = await fetch(api.stats.get.path, { credentials: "include" });
      if (!res.ok) throw new Error('Failed to fetch stats');
      return api.stats.get.responses[200].parse(await res.json());
    },
  });
}
