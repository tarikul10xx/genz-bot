import { useMe, useOrders } from "@/hooks/use-users";
import { useOrders as useAllOrders } from "@/hooks/use-orders";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { DollarSign, Upload, ShoppingBag, ArrowUpRight, ArrowDownLeft, Clock } from "lucide-react";
import { format } from "date-fns";
import { Link } from "wouter";

export default function Home() {
  const { data: user, isLoading } = useMe();
  // Fetch pending orders to show status
  const { data: myOrders } = useAllOrders(); 
  
  if (isLoading) return <div className="p-10 text-center animate-pulse text-white/50">Loading wallet...</div>;

  const recentTransactions = [
    // Mock transactions for UI if none exist, normally fetched
    { id: 1, type: "earning", amount: 12.50, date: new Date(), desc: "Sold 5 Gmail Accounts" },
    { id: 2, type: "purchase", amount: -5.00, date: new Date(Date.now() - 86400000), desc: "Bought Canva Pro" },
  ];

  return (
    <div className="space-y-8 animate-in fade-in duration-500">
      <header className="mb-8">
        <h1 className="text-3xl font-display font-bold text-white mb-2">My Wallet</h1>
        <p className="text-white/50">Manage your earnings and purchases.</p>
      </header>

      {/* Hero Balance Card */}
      <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
        <div className="md:col-span-2 relative overflow-hidden rounded-3xl p-8 border border-white/10 shadow-2xl bg-gradient-to-br from-blue-600/20 via-purple-600/20 to-pink-600/20">
          <div className="absolute inset-0 bg-noise opacity-20"></div>
          <div className="relative z-10 flex flex-col justify-between h-full min-h-[180px]">
            <div className="flex items-center justify-between">
              <div>
                <p className="text-sm font-medium text-white/60 uppercase tracking-wider mb-1">Total Balance</p>
                <h2 className="text-5xl font-display font-bold text-white tracking-tight">
                  ${user?.balance.toFixed(2) || "0.00"}
                </h2>
              </div>
              <div className="w-12 h-12 rounded-full bg-white/10 flex items-center justify-center backdrop-blur-md border border-white/20">
                <DollarSign className="w-6 h-6 text-white" />
              </div>
            </div>

            <div className="flex gap-4 mt-8">
              <Link href="/sell" className="flex items-center gap-2 px-6 py-3 rounded-xl bg-white text-black font-bold hover:bg-white/90 transition-all hover:scale-105 shadow-lg shadow-white/20">
                <Upload className="w-4 h-4" />
                Start Selling
              </Link>
              <Link href="/buy" className="flex items-center gap-2 px-6 py-3 rounded-xl bg-white/10 text-white font-bold hover:bg-white/20 transition-all border border-white/10 backdrop-blur-md">
                <ShoppingBag className="w-4 h-4" />
                Buy Items
              </Link>
            </div>
          </div>
        </div>

        {/* Quick Stats */}
        <div className="grid grid-rows-2 gap-6">
          <Card className="flex flex-col justify-center border-white/5 bg-secondary/40">
            <CardContent className="pt-6 flex items-center gap-4">
              <div className="w-12 h-12 rounded-xl bg-green-500/20 flex items-center justify-center text-green-400">
                <ArrowUpRight className="w-6 h-6" />
              </div>
              <div>
                <p className="text-sm text-white/50">Total Earnings</p>
                <p className="text-2xl font-bold text-white">$1,240.50</p>
              </div>
            </CardContent>
          </Card>
          <Card className="flex flex-col justify-center border-white/5 bg-secondary/40">
             <CardContent className="pt-6 flex items-center gap-4">
              <div className="w-12 h-12 rounded-xl bg-red-500/20 flex items-center justify-center text-red-400">
                <ArrowDownLeft className="w-6 h-6" />
              </div>
              <div>
                <p className="text-sm text-white/50">Total Spent</p>
                <p className="text-2xl font-bold text-white">$320.00</p>
              </div>
            </CardContent>
          </Card>
        </div>
      </div>

      {/* Pending Orders */}
      <section>
        <h3 className="text-xl font-bold text-white mb-4 flex items-center gap-2">
          <Clock className="w-5 h-5 text-yellow-500" /> Pending Submissions
        </h3>
        {myOrders?.filter(o => o.status === 'pending').length === 0 ? (
          <div className="p-8 rounded-2xl border border-dashed border-white/10 text-center text-white/30">
            No pending submissions.
          </div>
        ) : (
          <div className="grid gap-4">
            {myOrders?.filter(o => o.status === 'pending').map(order => (
              <Card key={order.id} className="bg-secondary/20 border-white/5">
                <CardContent className="pt-6 flex items-center justify-between">
                  <div>
                    <h4 className="font-bold text-white">{order.subcategory.name}</h4>
                    <p className="text-sm text-white/50">Submitted on {format(new Date(order.createdAt!), 'MMM d, yyyy')}</p>
                  </div>
                  <div className="px-3 py-1 rounded-full bg-yellow-500/20 text-yellow-400 text-xs font-bold border border-yellow-500/20">
                    PENDING REVIEW
                  </div>
                </CardContent>
              </Card>
            ))}
          </div>
        )}
      </section>

      {/* Recent Transactions */}
      <section>
        <h3 className="text-xl font-bold text-white mb-4">Recent Activity</h3>
        <div className="space-y-3">
          {recentTransactions.map((tx) => (
            <div key={tx.id} className="flex items-center justify-between p-4 rounded-2xl bg-secondary/30 border border-white/5 hover:bg-secondary/50 transition-colors">
              <div className="flex items-center gap-4">
                <div className={`w-10 h-10 rounded-full flex items-center justify-center ${tx.type === 'earning' ? 'bg-green-500/10 text-green-400' : 'bg-red-500/10 text-red-400'}`}>
                  {tx.type === 'earning' ? <ArrowUpRight className="w-5 h-5" /> : <ArrowDownLeft className="w-5 h-5" />}
                </div>
                <div>
                  <p className="font-medium text-white">{tx.desc}</p>
                  <p className="text-xs text-white/40">{format(tx.date, 'MMM d, h:mm a')}</p>
                </div>
              </div>
              <span className={`font-bold font-mono ${tx.type === 'earning' ? 'text-green-400' : 'text-white'}`}>
                {tx.type === 'earning' ? '+' : ''}{tx.amount.toFixed(2)}
              </span>
            </div>
          ))}
        </div>
      </section>
    </div>
  );
}
