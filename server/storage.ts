import { db } from "./db";
import { 
  users, categories, subcategories, orders, transactions, purchases, settings,
  type User, type InsertUser, type Subcategory, type Order, type Transaction, type Purchase 
} from "@shared/schema";
import { eq, desc, and } from "drizzle-orm";

export interface IStorage {
  // Users
  getUser(id: number): Promise<User | undefined>;
  getUserByTelegramId(telegramId: number): Promise<User | undefined>;
  createUser(user: InsertUser): Promise<User>;
  updateUserBalance(userId: number, amount: number): Promise<User>; // Helper to increment/decrement
  getAllUsers(): Promise<User[]>;

  // Categories & Subcategories
  getAllCategories(): Promise<(typeof categories.$inferSelect & { subcategories: typeof subcategories.$inferSelect[] })[]>;
  createCategory(category: typeof categories.$inferInsert): Promise<typeof categories.$inferSelect>;
  createSubcategory(subcategory: typeof subcategories.$inferInsert): Promise<Subcategory>;
  updateSubcategory(id: number, updates: Partial<Subcategory>): Promise<Subcategory>;
  getSubcategory(id: number): Promise<Subcategory | undefined>;

  // Orders
  createOrder(order: typeof orders.$inferInsert): Promise<Order>;
  getOrders(status?: string): Promise<(Order & { user: User, subcategory: Subcategory })[]>;
  getOrder(id: number): Promise<Order | undefined>;
  updateOrder(id: number, updates: Partial<Order>): Promise<Order>;

  // Transactions & Purchases
  createTransaction(tx: typeof transactions.$inferInsert): Promise<Transaction>;
  createPurchase(purchase: typeof purchases.$inferInsert): Promise<Purchase>;
  getUserPurchases(userId: number): Promise<Purchase[]>;
  getUserTransactions(userId: number): Promise<Transaction[]>;

  // Admin Stats
  getStats(): Promise<{ totalUsers: number, pendingOrders: number }>;
}

export class DatabaseStorage implements IStorage {
  async getUser(id: number): Promise<User | undefined> {
    const [user] = await db.select().from(users).where(eq(users.id, id));
    return user;
  }

  async getUserByTelegramId(telegramId: number): Promise<User | undefined> {
    const [user] = await db.select().from(users).where(eq(users.telegramId, telegramId));
    return user;
  }

  async createUser(user: InsertUser): Promise<User> {
    const [newUser] = await db.insert(users).values(user).returning();
    return newUser;
  }

  async updateUserBalance(userId: number, amount: number): Promise<User> {
    const [user] = await db.select().from(users).where(eq(users.id, userId));
    if (!user) throw new Error("User not found");
    
    const newBalance = (user.balance || 0) + amount;
    const [updated] = await db.update(users)
      .set({ balance: newBalance })
      .where(eq(users.id, userId))
      .returning();
    return updated;
  }

  async getAllUsers(): Promise<User[]> {
    return await db.select().from(users).orderBy(desc(users.createdAt));
  }

  async getAllCategories() {
    const cats = await db.select().from(categories);
    const subcats = await db.select().from(subcategories);
    
    return cats.map(cat => ({
      ...cat,
      subcategories: subcats.filter(s => s.categoryId === cat.id)
    }));
  }

  async createCategory(category: typeof categories.$inferInsert) {
    const [cat] = await db.insert(categories).values(category).returning();
    return cat;
  }

  async createSubcategory(subcategory: typeof subcategories.$inferInsert) {
    const [sub] = await db.insert(subcategories).values(subcategory).returning();
    return sub;
  }

  async updateSubcategory(id: number, updates: Partial<Subcategory>) {
    const [sub] = await db.update(subcategories).set(updates).where(eq(subcategories.id, id)).returning();
    return sub;
  }

  async getSubcategory(id: number) {
    const [sub] = await db.select().from(subcategories).where(eq(subcategories.id, id));
    return sub;
  }

  async createOrder(order: typeof orders.$inferInsert) {
    const [newOrder] = await db.insert(orders).values(order).returning();
    return newOrder;
  }

  async getOrders(status?: string) {
    const query = db.select({
      order: orders,
      user: users,
      subcategory: subcategories
    })
    .from(orders)
    .innerJoin(users, eq(orders.userId, users.id))
    .innerJoin(subcategories, eq(orders.subcategoryId, subcategories.id))
    .orderBy(desc(orders.createdAt));

    if (status) {
      query.where(eq(orders.status, status));
    }

    const results = await query;
    return results.map(r => ({
      ...r.order,
      user: r.user,
      subcategory: r.subcategory
    }));
  }

  async getOrder(id: number) {
    const [order] = await db.select().from(orders).where(eq(orders.id, id));
    return order;
  }

  async updateOrder(id: number, updates: Partial<Order>) {
    const [updated] = await db.update(orders).set(updates).where(eq(orders.id, id)).returning();
    return updated;
  }

  async createTransaction(tx: typeof transactions.$inferInsert) {
    const [newTx] = await db.insert(transactions).values(tx).returning();
    return newTx;
  }

  async createPurchase(purchase: typeof purchases.$inferInsert) {
    const [newP] = await db.insert(purchases).values(purchase).returning();
    return newP;
  }

  async getUserPurchases(userId: number) {
    return await db.select().from(purchases).where(eq(purchases.userId, userId)).orderBy(desc(purchases.createdAt));
  }

  async getUserTransactions(userId: number) {
    return await db.select().from(transactions).where(eq(transactions.userId, userId)).orderBy(desc(transactions.createdAt));
  }

  async getStats() {
    const userCount = await db.select({ count: users.id }).from(users);
    const orderCount = await db.select({ count: orders.id }).from(orders).where(eq(orders.status, "pending"));
    
    return {
      totalUsers: userCount.length,
      pendingOrders: orderCount.length
    };
  }
}

export const storage = new DatabaseStorage();
