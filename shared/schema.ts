import { pgTable, text, serial, integer, boolean, timestamp, real, bigint } from "drizzle-orm/pg-core";
import { relations } from "drizzle-orm";
import { createInsertSchema } from "drizzle-zod";
import { z } from "zod";

// === TABLE DEFINITIONS ===

// Users Table
export const users = pgTable("users", {
  id: serial("id").primaryKey(),
  telegramId: bigint("telegram_id", { mode: "number" }).unique().notNull(),
  username: text("username"),
  fullName: text("full_name"),
  balance: real("balance").default(0).notNull(), // Earning balance
  language: text("language").default("en"),
  isAdmin: boolean("is_admin").default(false),
  createdAt: timestamp("created_at").defaultNow(),
});

// Categories (for Selling Files)
export const categories = pgTable("categories", {
  id: serial("id").primaryKey(),
  name: text("name").notNull(),
  isActive: boolean("is_active").default(true),
});

// Subcategories (Specific items to sell with rates)
export const subcategories = pgTable("subcategories", {
  id: serial("id").primaryKey(),
  categoryId: integer("category_id").references(() => categories.id).notNull(),
  name: text("name").notNull(), // e.g., "Gmail New", "Facebook Old"
  rate: real("rate").notNull(), // Rate per item
  isActiveToday: boolean("is_active_today").default(true), // Admin toggles this daily
  formatInstruction: text("format_instruction"), // e.g., "email:pass:recovery"
});

// Orders (User Selling Files to Admin)
export const orders = pgTable("orders", {
  id: serial("id").primaryKey(),
  userId: integer("user_id").references(() => users.id).notNull(),
  subcategoryId: integer("subcategory_id").references(() => subcategories.id).notNull(),
  fileContent: text("file_content").notNull(), // The actual data submitted
  status: text("status", { enum: ["pending", "approved", "rejected"] }).default("pending").notNull(),
  adminResponse: text("admin_response"), // Reason for rejection or notes
  createdAt: timestamp("created_at").defaultNow(),
});

// Transactions (History of earnings and spending)
export const transactions = pgTable("transactions", {
  id: serial("id").primaryKey(),
  userId: integer("user_id").references(() => users.id).notNull(),
  amount: real("amount").notNull(),
  type: text("type", { enum: ["deposit", "withdraw", "earning", "purchase"] }).notNull(),
  description: text("description"),
  createdAt: timestamp("created_at").defaultNow(),
});

// Purchase History (User Buying Mail/Accounts from System)
export const purchases = pgTable("purchases", {
  id: serial("id").primaryKey(),
  userId: integer("user_id").references(() => users.id).notNull(),
  productId: text("product_id").notNull(), // External ID from hsmail or internal
  productName: text("product_name").notNull(),
  quantity: integer("quantity").notNull(),
  totalCost: real("total_cost").notNull(),
  data: text("data"), // Delivered accounts (pipe separated or similar)
  createdAt: timestamp("created_at").defaultNow(),
});

// Admin Settings (Global toggles)
export const settings = pgTable("settings", {
  id: serial("id").primaryKey(),
  key: text("key").unique().notNull(), // e.g., "usd_rate"
  value: text("value").notNull(),
});

// === RELATIONS ===
export const subcategoriesRelations = relations(subcategories, ({ one }) => ({
  category: one(categories, {
    fields: [subcategories.categoryId],
    references: [categories.id],
  }),
}));

export const ordersRelations = relations(orders, ({ one }) => ({
  user: one(users, {
    fields: [orders.userId],
    references: [users.id],
  }),
  subcategory: one(subcategories, {
    fields: [orders.subcategoryId],
    references: [subcategories.id],
  }),
}));

export const purchasesRelations = relations(purchases, ({ one }) => ({
  user: one(users, {
    fields: [purchases.userId],
    references: [users.id],
  }),
}));

// === ZOD SCHEMAS ===
export const insertUserSchema = createInsertSchema(users).omit({ id: true, createdAt: true, balance: true });
export const insertCategorySchema = createInsertSchema(categories).omit({ id: true });
export const insertSubcategorySchema = createInsertSchema(subcategories).omit({ id: true });
export const insertOrderSchema = createInsertSchema(orders).omit({ id: true, createdAt: true, status: true, adminResponse: true });
export const insertTransactionSchema = createInsertSchema(transactions).omit({ id: true, createdAt: true });
export const insertPurchaseSchema = createInsertSchema(purchases).omit({ id: true, createdAt: true });

// === TYPES ===
export type User = typeof users.$inferSelect;
export type Subcategory = typeof subcategories.$inferSelect;
export type Order = typeof orders.$inferSelect;
export type Transaction = typeof transactions.$inferSelect;
export type Purchase = typeof purchases.$inferSelect;
