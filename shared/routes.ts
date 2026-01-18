import { z } from 'zod';
import { 
  insertUserSchema, 
  insertCategorySchema, 
  insertSubcategorySchema, 
  insertOrderSchema,
  users, categories, subcategories, orders, transactions, purchases 
} from './schema';

// Shared error schemas
export const errorSchemas = {
  validation: z.object({
    message: z.string(),
    field: z.string().optional(),
  }),
  notFound: z.object({
    message: z.string(),
  }),
  internal: z.object({
    message: z.string(),
  }),
};

export const api = {
  // === USERS ===
  users: {
    me: {
      method: 'GET' as const,
      path: '/api/users/me',
      responses: {
        200: z.custom<typeof users.$inferSelect>(),
        404: errorSchemas.notFound,
      }
    },
    list: {
      method: 'GET' as const,
      path: '/api/users',
      responses: {
        200: z.array(z.custom<typeof users.$inferSelect>()),
      }
    },
    updateBalance: {
      method: 'PATCH' as const,
      path: '/api/users/:id/balance',
      input: z.object({ amount: z.number(), type: z.enum(["deposit", "withdraw", "earning", "purchase"]), description: z.string().optional() }),
      responses: {
        200: z.custom<typeof users.$inferSelect>(),
        404: errorSchemas.notFound,
      }
    }
  },

  // === CATEGORIES & SUBCATEGORIES ===
  categories: {
    list: {
      method: 'GET' as const,
      path: '/api/categories',
      responses: {
        200: z.array(z.custom<typeof categories.$inferSelect & { subcategories: typeof subcategories.$inferSelect[] }>()),
      }
    },
    create: {
      method: 'POST' as const,
      path: '/api/categories',
      input: insertCategorySchema,
      responses: {
        201: z.custom<typeof categories.$inferSelect>(),
      }
    },
    update: {
      method: 'PUT' as const,
      path: '/api/categories/:id',
      input: insertCategorySchema.partial(),
      responses: {
        200: z.custom<typeof categories.$inferSelect>(),
      }
    }
  },
  subcategories: {
    create: {
      method: 'POST' as const,
      path: '/api/subcategories',
      input: insertSubcategorySchema,
      responses: {
        201: z.custom<typeof subcategories.$inferSelect>(),
      }
    },
    update: {
      method: 'PUT' as const,
      path: '/api/subcategories/:id',
      input: insertSubcategorySchema.partial(),
      responses: {
        200: z.custom<typeof subcategories.$inferSelect>(),
      }
    },
    toggleToday: {
      method: 'PATCH' as const,
      path: '/api/subcategories/:id/toggle',
      input: z.object({ isActiveToday: z.boolean() }),
      responses: {
        200: z.custom<typeof subcategories.$inferSelect>(),
      }
    }
  },

  // === ORDERS (SELLING) ===
  orders: {
    list: {
      method: 'GET' as const,
      path: '/api/orders',
      input: z.object({ status: z.enum(["pending", "approved", "rejected"]).optional() }).optional(),
      responses: {
        200: z.array(z.custom<typeof orders.$inferSelect & { user: typeof users.$inferSelect, subcategory: typeof subcategories.$inferSelect }>()),
      }
    },
    create: {
      method: 'POST' as const,
      path: '/api/orders',
      input: insertOrderSchema,
      responses: {
        201: z.custom<typeof orders.$inferSelect>(),
        400: z.object({ message: z.string() }), // e.g., if subcategory is not active today
      }
    },
    respond: {
      method: 'PATCH' as const,
      path: '/api/orders/:id/respond',
      input: z.object({ 
        status: z.enum(["approved", "rejected"]), 
        adminResponse: z.string().optional() 
      }),
      responses: {
        200: z.custom<typeof orders.$inferSelect>(),
      }
    }
  },

  // === BUYING (HSMAIL INTEGRATION) ===
  shop: {
    buy: {
      method: 'POST' as const,
      path: '/api/shop/buy',
      input: z.object({
        productId: z.string(),
        quantity: z.number().min(1),
      }),
      responses: {
        200: z.object({ 
          success: z.boolean(),
          message: z.string(),
          data: z.array(z.string()).optional(),
          transId: z.string().optional()
        }),
        400: z.object({ message: z.string() }),
      }
    },
    products: {
      method: 'GET' as const,
      path: '/api/shop/products',
      responses: {
        200: z.array(z.object({
          id: z.string(),
          name: z.string(),
          price: z.number(),
          stock: z.number().optional()
        }))
      }
    }
  },
  
  // === ADMIN STATS ===
  stats: {
    get: {
      method: 'GET' as const,
      path: '/api/admin/stats',
      responses: {
        200: z.object({
          totalUsers: z.number(),
          pendingOrders: z.number(),
          todayPayout: z.number(),
        })
      }
    }
  }
};

export function buildUrl(path: string, params?: Record<string, string | number>): string {
  let url = path;
  if (params) {
    Object.entries(params).forEach(([key, value]) => {
      if (url.includes(`:${key}`)) {
        url = url.replace(`:${key}`, String(value));
      }
    });
  }
  return url;
}
