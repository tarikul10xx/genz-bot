import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { api, buildUrl } from "@shared/routes";
import { z } from "zod";

export function useCategories() {
  return useQuery({
    queryKey: [api.categories.list.path],
    queryFn: async () => {
      const res = await fetch(api.categories.list.path, { credentials: "include" });
      if (!res.ok) throw new Error('Failed to fetch categories');
      return api.categories.list.responses[200].parse(await res.json());
    },
  });
}

export function useCreateCategory() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (data: z.infer<typeof api.categories.create.input>) => {
      const res = await fetch(api.categories.create.path, {
        method: api.categories.create.method,
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(data),
        credentials: "include",
      });
      if (!res.ok) throw new Error('Failed to create category');
      return api.categories.create.responses[201].parse(await res.json());
    },
    onSuccess: () => queryClient.invalidateQueries({ queryKey: [api.categories.list.path] }),
  });
}

export function useCreateSubcategory() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (data: z.infer<typeof api.subcategories.create.input>) => {
      const res = await fetch(api.subcategories.create.path, {
        method: api.subcategories.create.method,
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(data),
        credentials: "include",
      });
      if (!res.ok) throw new Error('Failed to create subcategory');
      return api.subcategories.create.responses[201].parse(await res.json());
    },
    onSuccess: () => queryClient.invalidateQueries({ queryKey: [api.categories.list.path] }),
  });
}

export function useToggleSubcategoryToday() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async ({ id, isActiveToday }: { id: number, isActiveToday: boolean }) => {
      const url = buildUrl(api.subcategories.toggleToday.path, { id });
      const res = await fetch(url, {
        method: api.subcategories.toggleToday.method,
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ isActiveToday }),
        credentials: "include",
      });
      if (!res.ok) throw new Error('Failed to toggle subcategory');
      return api.subcategories.toggleToday.responses[200].parse(await res.json());
    },
    onSuccess: () => queryClient.invalidateQueries({ queryKey: [api.categories.list.path] }),
  });
}
