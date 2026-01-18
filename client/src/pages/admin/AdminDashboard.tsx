import { useAdminStats } from "@/hooks/use-shop";
import { Card, CardContent } from "@/components/ui/card";
import { Users, FileText, DollarSign, TrendingUp } from "lucide-react";
import { BarChart, Bar, XAxis, YAxis, Tooltip, ResponsiveContainer, Cell } from 'recharts';

export default function AdminDashboard() {
  const { data: stats, isLoading } = useAdminStats();

  // Mock data for the chart since we don't have a real time-series API endpoint for this demo
  const chartData = [
    { name: 'Mon', revenue: 120 },
    { name: 'Tue', revenue: 200 },
    { name: 'Wed', revenue: 150 },
    { name: 'Thu', revenue: 300 },
    { name: 'Fri', revenue: 250 },
    { name: 'Sat', revenue: 350 },
    { name: 'Sun', revenue: 400 },
  ];

  if (isLoading) return <div className="p-10 text-center animate-pulse text-white/50">Loading dashboard...</div>;

  const statCards = [
    { label: "Total Users", value: stats?.totalUsers || 0, icon: Users, color: "text-blue-400", bg: "bg-blue-500/10" },
    { label: "Pending Orders", value: stats?.pendingOrders || 0, icon: FileText, color: "text-yellow-400", bg: "bg-yellow-500/10" },
    { label: "Today's Payout", value: `$${stats?.todayPayout.toFixed(2)}`, icon: DollarSign, color: "text-green-400", bg: "bg-green-500/10" },
    { label: "Growth", value: "+12%", icon: TrendingUp, color: "text-purple-400", bg: "bg-purple-500/10" },
  ];

  return (
    <div className="space-y-8 animate-in fade-in duration-500">
      <header>
        <h1 className="text-3xl font-display font-bold text-white mb-2">Admin Dashboard</h1>
        <p className="text-white/50">Overview of platform performance.</p>
      </header>

      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        {statCards.map((stat, i) => (
          <Card key={i} className="bg-secondary/30 border-white/5">
            <CardContent className="pt-6 flex items-center gap-4">
              <div className={`w-12 h-12 rounded-xl flex items-center justify-center ${stat.bg} ${stat.color}`}>
                <stat.icon className="w-6 h-6" />
              </div>
              <div>
                <p className="text-sm text-white/50">{stat.label}</p>
                <p className="text-2xl font-bold text-white">{stat.value}</p>
              </div>
            </CardContent>
          </Card>
        ))}
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        <Card className="lg:col-span-2 bg-secondary/30 border-white/5">
          <CardContent className="pt-6">
            <h3 className="text-lg font-bold text-white mb-6">Revenue Overview</h3>
            <div className="h-[300px] w-full">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={chartData}>
                  <XAxis 
                    dataKey="name" 
                    stroke="#ffffff33" 
                    fontSize={12} 
                    tickLine={false} 
                    axisLine={false} 
                  />
                  <YAxis 
                    stroke="#ffffff33" 
                    fontSize={12} 
                    tickLine={false} 
                    axisLine={false} 
                    tickFormatter={(value) => `$${value}`} 
                  />
                  <Tooltip 
                    contentStyle={{ backgroundColor: '#111827', borderColor: '#374151', borderRadius: '8px', color: '#fff' }}
                    itemStyle={{ color: '#fff' }}
                    cursor={{ fill: '#ffffff10' }}
                  />
                  <Bar dataKey="revenue" radius={[4, 4, 0, 0]}>
                    {chartData.map((entry, index) => (
                      <Cell key={`cell-${index}`} fill={index === chartData.length - 1 ? '#fff' : '#ffffff40'} />
                    ))}
                  </Bar>
                </BarChart>
              </ResponsiveContainer>
            </div>
          </CardContent>
        </Card>

        <Card className="bg-secondary/30 border-white/5">
          <CardContent className="pt-6">
            <h3 className="text-lg font-bold text-white mb-4">Quick Actions</h3>
            <div className="space-y-2">
              <button className="w-full text-left p-4 rounded-xl bg-white/5 hover:bg-white/10 transition-colors border border-white/5 text-sm font-medium">
                Add New Category
              </button>
              <button className="w-full text-left p-4 rounded-xl bg-white/5 hover:bg-white/10 transition-colors border border-white/5 text-sm font-medium">
                Update Global Rates
              </button>
              <button className="w-full text-left p-4 rounded-xl bg-white/5 hover:bg-white/10 transition-colors border border-white/5 text-sm font-medium">
                Export User Data
              </button>
            </div>
          </CardContent>
        </Card>
      </div>
    </div>
  );
}
