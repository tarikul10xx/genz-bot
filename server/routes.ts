import type { Express } from "express";
import { createServer, type Server } from "http";
import { storage } from "./storage";
import { api } from "@shared/routes";
import { z } from "zod";
import { insertOrderSchema } from "@shared/schema";
import { startBot } from "./bot";

export async function registerRoutes(
  httpServer: Server,
  app: Express
): Promise<Server> {
  // Start the bot
  startBot();

  // === USERS ===
  app.get(api.users.list.path, async (req, res) => {
    const users = await storage.getAllUsers();
    res.json(users);
  });

  app.get(api.users.me.path, async (req, res) => {
    // For now, simulate a logged-in user (User ID 1) since we don't have auth in Lite Mode yet.
    // In a real app, this would use req.user.id
    let user = await storage.getUser(1);
    
    // Auto-create a test user if none exists (for demo purposes)
    if (!user) {
      user = await storage.createUser({
        telegramId: 123456789,
        username: "demo_user",
        fullName: "Demo User",
        language: "en",
        isAdmin: true
      });
    }
    
    res.json(user);
  });

  app.patch(api.users.updateBalance.path, async (req, res) => {
    const userId = Number(req.params.id);
    const { amount, type, description } = req.body;
    
    // If type is withdraw/purchase, amount should decrease balance (pass negative or handle logic)
    // storage.updateUserBalance simply adds the amount.
    const finalAmount = (type === "withdraw" || type === "purchase") ? -Math.abs(amount) : Math.abs(amount);
    
    await storage.createTransaction({
      userId,
      amount: finalAmount,
      type,
      description: description || `Manual ${type}`
    });
    
    const updatedUser = await storage.updateUserBalance(userId, finalAmount);
    res.json(updatedUser);
  });

  // === CATEGORIES ===
  app.get(api.categories.list.path, async (req, res) => {
    const cats = await storage.getAllCategories();
    res.json(cats);
  });

  app.post(api.categories.create.path, async (req, res) => {
    const input = api.categories.create.input.parse(req.body);
    const cat = await storage.createCategory(input);
    res.status(201).json(cat);
  });

  app.put(api.categories.update.path, async (req, res) => {
    // Implementation for update category name if needed
    res.sendStatus(501);
  });

  app.post(api.subcategories.create.path, async (req, res) => {
    const input = api.subcategories.create.input.parse(req.body);
    const sub = await storage.createSubcategory(input);
    res.status(201).json(sub);
  });

  app.put(api.subcategories.update.path, async (req, res) => {
    const id = Number(req.params.id);
    const input = api.subcategories.update.input.parse(req.body);
    const sub = await storage.updateSubcategory(id, input);
    res.json(sub);
  });

  app.patch(api.subcategories.toggleToday.path, async (req, res) => {
    const id = Number(req.params.id);
    const { isActiveToday } = req.body;
    const sub = await storage.updateSubcategory(id, { isActiveToday });
    res.json(sub);
  });

  // === ORDERS ===
  app.get(api.orders.list.path, async (req, res) => {
    const status = req.query.status as string;
    const orders = await storage.getOrders(status);
    res.json(orders);
  });

  app.post(api.orders.create.path, async (req, res) => {
    const input = insertOrderSchema.parse(req.body);
    
    // Check if subcategory is active today
    const sub = await storage.getSubcategory(input.subcategoryId);
    if (!sub) return res.status(404).json({ message: "Item not found" });
    if (!sub.isActiveToday) {
      return res.status(400).json({ message: "This item is currently OFF for today." });
    }

    const order = await storage.createOrder(input);
    res.status(201).json(order);
  });

  app.patch(api.orders.respond.path, async (req, res) => {
    const id = Number(req.params.id);
    const { status, adminResponse } = req.body;
    const order = await storage.getOrder(id);
    
    if (!order) return res.status(404).json({ message: "Order not found" });
    if (order.status !== "pending") return res.status(400).json({ message: "Order already processed" });

    if (status === "approved") {
      // 1. Update Order
      await storage.updateOrder(id, { status, adminResponse });
      
      // 2. Get Rate
      const sub = await storage.getSubcategory(order.subcategoryId);
      if (sub) {
        // 3. Add Balance
        await storage.updateUserBalance(order.userId, sub.rate);
        // 4. Log Transaction
        await storage.createTransaction({
          userId: order.userId,
          amount: sub.rate,
          type: "earning",
          description: `Sold ${sub.name} (Order #${id})`
        });
      }
    } else {
      // Just reject
      await storage.updateOrder(id, { status, adminResponse });
    }
    
    const updated = await storage.getOrder(id);
    res.json(updated);
  });

  // === SHOP (HSMAIL MOCK) ===
  app.get(api.shop.products.path, async (req, res) => {
    // Mock products response
    res.json([
      { id: "1", name: "Gmail New (Fresh)", price: 0.10, stock: 100 },
      { id: "2", name: "Outlook Old (2018)", price: 0.50, stock: 20 },
      { id: "3", name: "Facebook 2FA", price: 1.20, stock: 50 },
    ]);
  });

  app.post(api.shop.buy.path, async (req, res) => {
    const { productId, quantity } = req.body;
    const userId = 1; // Demo User
    
    // Mock Price Logic
    const prices: Record<string, number> = { "1": 0.10, "2": 0.50, "3": 1.20 };
    const price = prices[productId] || 1.0;
    const totalCost = price * quantity;
    
    const user = await storage.getUser(userId);
    if (!user || user.balance < totalCost) {
      return res.status(400).json({ message: "Insufficient earning balance" });
    }

    // Deduct Balance
    await storage.updateUserBalance(userId, -totalCost);
    await storage.createTransaction({
      userId,
      amount: -totalCost,
      type: "purchase",
      description: `Bought ${quantity}x Product #${productId}`
    });

    // Create Purchase Record
    // In a real app, call hsmail API here to get accounts
    const mockAccounts = Array(quantity).fill("user:pass:token").map((s, i) => `${s}_${i}`);
    
    await storage.createPurchase({
      userId,
      productId,
      productName: `Product ${productId}`,
      quantity,
      totalCost,
      data: mockAccounts.join("\n")
    });

    res.json({
      success: true,
      message: "Purchase successful",
      data: mockAccounts
    });
  });

  // === STATS ===
  app.get(api.stats.get.path, async (req, res) => {
    const stats = await storage.getStats();
    res.json({
      ...stats,
      todayPayout: 0 // Mock
    });
  });
  
  // === SEED DATA ===
  await seed();

  return httpServer;
}

async function seed() {
  const cats = await storage.getAllCategories();
  if (cats.length === 0) {
    console.log("Seeding database...");
    
    // Categories
    const social = await storage.createCategory({ name: "Social Media", isActive: true });
    const email = await storage.createCategory({ name: "Email Accounts", isActive: true });
    
    // Subcategories
    await storage.createSubcategory({ categoryId: email.id, name: "Gmail New", rate: 5, isActiveToday: true, formatInstruction: "email:pass:recovery" });
    await storage.createSubcategory({ categoryId: email.id, name: "Outlook Fresh", rate: 3, isActiveToday: false, formatInstruction: "email:pass" });
    await storage.createSubcategory({ categoryId: social.id, name: "Facebook Old", rate: 25, isActiveToday: true, formatInstruction: "uid:pass:2fa" });
  }
}
