# FlashMarket

## Overview

FlashMarket is a digital marketplace platform combining a React web application with a Telegram bot integration. Users can sell digital files (like email accounts) to earn balance and purchase products from the shop. The system features a dual interface: a modern web dashboard for browsing, buying, and selling, plus a Telegram bot for quick mobile access. Admins can manage orders, set rates, and approve/reject user submissions.

## User Preferences

Preferred communication style: Simple, everyday language.

## System Architecture

### Frontend Architecture
- **Framework**: React 18 with TypeScript
- **Routing**: Wouter (lightweight alternative to React Router)
- **State Management**: TanStack React Query for server state caching and synchronization
- **Styling**: Tailwind CSS with custom dark theme, shadcn/ui components (Radix UI primitives)
- **Animations**: Framer Motion for page transitions and micro-interactions
- **Build Tool**: Vite with custom development plugins for Replit integration

### Backend Architecture
- **Framework**: Express.js 5 on Node.js with TypeScript
- **API Design**: RESTful endpoints defined in `shared/routes.ts` with Zod schemas for type-safe validation
- **Database ORM**: Drizzle ORM with PostgreSQL dialect
- **Bot Integration**: node-telegram-bot-api for Telegram bot functionality (polling mode)

### Data Storage
- **Primary Database**: PostgreSQL (configured via DATABASE_URL environment variable)
- **Schema Location**: `shared/schema.ts` using Drizzle's pgTable definitions
- **Migrations**: Drizzle Kit (`drizzle-kit push` for schema sync)

### Key Data Models
- **Users**: Telegram-linked accounts with balance tracking and admin flags
- **Categories/Subcategories**: Hierarchical product organization with daily availability toggles and pricing rates
- **Orders**: User file submissions with pending/approved/rejected workflow
- **Transactions**: Balance history for earnings and purchases
- **Purchases**: Shop purchase records

### Authentication
- Currently simplified (demo mode returns user ID 1)
- Designed for Telegram-based authentication via bot integration
- Admin role determined by `isAdmin` boolean on user record

### Code Organization
```
client/           # React frontend
  src/
    components/   # UI components (shadcn/ui based)
    hooks/        # Custom React hooks for API calls
    pages/        # Route components
    lib/          # Utilities and query client
server/           # Express backend
  routes.ts       # API endpoint handlers
  storage.ts      # Database access layer
  bot.ts          # Telegram bot logic
shared/           # Shared between client/server
  schema.ts       # Drizzle database schema
  routes.ts       # API route definitions with Zod types
```

## External Dependencies

### Database
- **PostgreSQL**: Primary data store, connection via `DATABASE_URL` environment variable
- **Drizzle ORM**: Type-safe database queries and schema management

### Telegram Integration
- **node-telegram-bot-api**: Bot framework for user interactions
- **Environment Variables**: `BOT_TOKEN` for Telegram API authentication

### UI Component Libraries
- **Radix UI**: Accessible primitive components (dialogs, dropdowns, tooltips, etc.)
- **shadcn/ui**: Pre-styled component collection built on Radix
- **Lucide React**: Icon library

### Additional Services (Referenced in Python files)
- The attached Python files suggest planned features for:
  - Binance API integration for USD/BDT exchange rates
  - aiosqlite for local caching (legacy/alternative implementation)
  - Multiple admin routing for specialized tasks (files admin, withdrawals admin)

### Build & Development
- **Vite**: Development server with HMR
- **esbuild**: Production bundling for server code
- **TypeScript**: Full type coverage across client, server, and shared code