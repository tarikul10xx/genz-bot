import { useMe } from "@/hooks/use-users";
import { Link, useLocation } from "wouter";
import { 
  Home, 
  Upload, 
  ShoppingCart, 
  User, 
  Settings, 
  LayoutDashboard, 
  ListOrdered, 
  DollarSign, 
  Menu,
  X
} from "lucide-react";
import { useState } from "react";
import { motion, AnimatePresence } from "framer-motion";

export function Shell({ children }: { children: React.ReactNode }) {
  const { data: user } = useMe();
  const [location] = useLocation();
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);

  // Define nav items based on role
  const userNav = [
    { name: "Wallet", icon: Home, href: "/" },
    { name: "Sell File", icon: Upload, href: "/sell" },
    { name: "Buy Accounts", icon: ShoppingCart, href: "/buy" },
    { name: "Profile", icon: User, href: "/profile" },
  ];

  const adminNav = [
    { name: "Dashboard", icon: LayoutDashboard, href: "/admin" },
    { name: "Orders", icon: ListOrdered, href: "/admin/orders" },
    { name: "Sell Rates", icon: DollarSign, href: "/admin/rates" },
    { name: "Users", icon: User, href: "/admin/users" },
  ];

  const navItems = user?.isAdmin ? adminNav : userNav;

  return (
    <div className="min-h-screen bg-background text-foreground flex relative">
      {/* Desktop Sidebar */}
      <aside className="hidden md:flex flex-col w-64 fixed h-full glass-panel z-20 border-r border-white/5">
        <div className="p-8">
          <h1 className="text-2xl font-bold font-display tracking-tight premium-gradient-text">
            Flash<span className="text-white/40">Market</span>
          </h1>
        </div>
        
        <nav className="flex-1 px-4 space-y-2 overflow-y-auto">
          {navItems.map((item) => {
            const isActive = location === item.href;
            return (
              <Link key={item.name} href={item.href} className={
                `nav-item group ${isActive ? 'nav-item-active' : 'nav-item-inactive'}`
              }>
                <item.icon className={`w-5 h-5 ${isActive ? 'text-black' : 'text-current group-hover:text-white'}`} />
                <span>{item.name}</span>
              </Link>
            );
          })}
        </nav>

        <div className="p-4 border-t border-white/5 bg-black/20">
          <div className="flex items-center gap-3">
            <div className="w-10 h-10 rounded-full bg-gradient-to-tr from-white/20 to-white/5 flex items-center justify-center font-bold text-white border border-white/10">
              {user?.username?.[0]?.toUpperCase() || "U"}
            </div>
            <div className="flex flex-col overflow-hidden">
              <span className="text-sm font-medium truncate text-white">{user?.username || "User"}</span>
              <span className="text-xs text-white/50 truncate">${user?.balance.toFixed(2) || "0.00"}</span>
            </div>
          </div>
        </div>
      </aside>

      {/* Mobile Header */}
      <div className="md:hidden fixed top-0 w-full z-30 glass-panel border-b border-white/5 px-4 py-3 flex justify-between items-center">
        <h1 className="text-xl font-bold font-display premium-gradient-text">
          Flash<span className="text-white/40">Market</span>
        </h1>
        <button onClick={() => setMobileMenuOpen(!mobileMenuOpen)} className="p-2 text-white/70">
          {mobileMenuOpen ? <X /> : <Menu />}
        </button>
      </div>

      {/* Mobile Menu Overlay */}
      <AnimatePresence>
        {mobileMenuOpen && (
          <motion.div
            initial={{ opacity: 0, y: -20 }}
            animate={{ opacity: 1, y: 0 }}
            exit={{ opacity: 0, y: -20 }}
            className="fixed inset-0 z-20 bg-background/95 backdrop-blur-xl pt-20 px-6 md:hidden"
          >
            <nav className="space-y-4">
              {navItems.map((item) => (
                <Link key={item.name} href={item.href} onClick={() => setMobileMenuOpen(false)}>
                  <div className={`flex items-center gap-4 p-4 rounded-xl border ${location === item.href ? 'bg-white text-black border-white' : 'bg-secondary/50 text-white/70 border-white/5'}`}>
                    <item.icon className="w-6 h-6" />
                    <span className="text-lg font-medium">{item.name}</span>
                  </div>
                </Link>
              ))}
              {user?.isAdmin && (
                 <Link href="/" onClick={() => setMobileMenuOpen(false)}>
                  <div className="flex items-center gap-4 p-4 rounded-xl border border-white/5 text-white/50 hover:bg-white/5 mt-8">
                    <Home className="w-6 h-6" />
                    <span className="text-lg font-medium">Switch to User View</span>
                  </div>
                </Link>
              )}
            </nav>
          </motion.div>
        )}
      </AnimatePresence>

      {/* Main Content */}
      <main className="flex-1 md:ml-64 w-full p-4 md:p-8 pt-20 md:pt-8 min-h-screen">
        <div className="max-w-6xl mx-auto">
          {children}
        </div>
      </main>
    </div>
  );
}
