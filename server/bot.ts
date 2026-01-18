import TelegramBot from "node-telegram-bot-api";
import { storage } from "./storage";

let bot: TelegramBot | null = null;

export function startBot() {
  if (bot) return bot;

  const token = process.env.BOT_TOKEN;
  if (!token) {
    console.log("BOT_TOKEN not set, skipping bot initialization.");
    return null;
  }

  console.log("Starting Telegram Bot...");
  // Polling mode for simplicity in this environment
  bot = new TelegramBot(token, { polling: true });

  // Handle /start
  bot.onText(/\/start/, async (msg) => {
    const chatId = msg.chat.id;
    const userId = msg.from?.id;
    const username = msg.from?.username;
    const firstName = msg.from?.first_name;

    if (!userId) return;

    try {
      let user = await storage.getUserByTelegramId(userId);
      if (!user) {
        user = await storage.createUser({
          telegramId: userId,
          username: username || `user_${userId}`,
          fullName: firstName || "User",
          language: "en",
          isAdmin: false
        });
      }

      await bot?.sendMessage(chatId, `Welcome ${user.fullName}! \n\nUse the Web App to manage your orders and wallet.`, {
        reply_markup: {
          inline_keyboard: [
            [{ text: "💰 Check Balance", callback_data: "check_balance" }],
            [{ text: "🌐 Open Web App", url: "https://replit.com" }] // Placeholder URL
          ]
        }
      });
    } catch (err) {
      console.error("Bot Error:", err);
    }
  });

  // Handle Callback Queries
  bot.on("callback_query", async (query) => {
    const chatId = query.message?.chat.id;
    const data = query.data;
    const userId = query.from.id;

    if (!chatId) return;

    if (data === "check_balance") {
      const user = await storage.getUserByTelegramId(userId);
      if (user) {
        await bot?.answerCallbackQuery(query.id);
        await bot?.sendMessage(chatId, `Your Earning Balance: $${user.balance.toFixed(2)}`);
      } else {
        await bot?.answerCallbackQuery(query.id, { text: "User not found." });
      }
    }
  });

  console.log("Telegram Bot started successfully.");
  return bot;
}
