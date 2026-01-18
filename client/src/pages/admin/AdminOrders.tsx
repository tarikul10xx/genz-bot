import { useOrders, useRespondOrder } from "@/hooks/use-orders";
import { Card, CardContent } from "@/components/ui/card";
import { format } from "date-fns";
import { Check, X, Eye, FileText } from "lucide-react";
import { useState } from "react";
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogDescription } from "@/components/ui/dialog";
import { useToast } from "@/hooks/use-toast";

export default function AdminOrders() {
  const { data: orders, isLoading } = useOrders("pending");
  const { mutate: respondOrder, isPending } = useRespondOrder();
  const { toast } = useToast();

  const [selectedOrder, setSelectedOrder] = useState<any>(null);
  const [rejectReason, setRejectReason] = useState("");
  const [isRejectModalOpen, setIsRejectModalOpen] = useState(false);

  const handleApprove = (id: number) => {
    respondOrder({ id, status: "approved" }, {
      onSuccess: () => {
        toast({ title: "Order Approved", className: "text-green-500 bg-green-500/10" });
      }
    });
  };

  const handleReject = () => {
    if (!selectedOrder) return;
    respondOrder({ id: selectedOrder.id, status: "rejected", adminResponse: rejectReason }, {
      onSuccess: () => {
        setIsRejectModalOpen(false);
        setRejectReason("");
        toast({ title: "Order Rejected", variant: "destructive" });
      }
    });
  };

  const openRejectModal = (order: any) => {
    setSelectedOrder(order);
    setIsRejectModalOpen(true);
  };

  if (isLoading) return <div className="p-10 text-center animate-pulse text-white/50">Loading orders...</div>;

  return (
    <div className="space-y-8 animate-in fade-in duration-500">
       <header>
        <h1 className="text-3xl font-display font-bold text-white mb-2">Review Orders</h1>
        <p className="text-white/50">Approve valid submissions to credit user balances.</p>
      </header>

      {orders?.length === 0 ? (
         <div className="p-12 text-center border border-dashed border-white/10 rounded-2xl text-white/30">
           No pending orders to review. Good job!
         </div>
      ) : (
        <div className="grid gap-4">
          {orders?.map((order) => (
            <Card key={order.id} className="bg-secondary/30 border-white/5 overflow-hidden">
              <div className="flex flex-col md:flex-row">
                <div className="p-6 flex-1 space-y-4">
                  <div className="flex justify-between items-start">
                    <div>
                      <h3 className="font-bold text-lg text-white">{order.subcategory.name}</h3>
                      <p className="text-sm text-white/50">User: <span className="text-white">{order.user.username || `User #${order.user.id}`}</span></p>
                    </div>
                    <div className="text-right">
                      <p className="font-mono text-green-400 font-bold">${(order.subcategory.rate * (order.fileContent.split('\n').length)).toFixed(2)}</p>
                      <p className="text-xs text-white/40">{order.fileContent.split('\n').length} items</p>
                    </div>
                  </div>

                  <div className="bg-black/30 rounded-lg p-3 font-mono text-xs text-white/70 max-h-32 overflow-y-auto whitespace-pre-wrap border border-white/5">
                    {order.fileContent}
                  </div>
                  
                  <div className="text-xs text-white/30 pt-2 flex gap-2 items-center">
                    <ClockIcon className="w-3 h-3" />
                    Submitted {format(new Date(order.createdAt!), 'PPpp')}
                  </div>
                </div>

                <div className="p-6 md:w-48 bg-black/20 md:border-l border-t md:border-t-0 border-white/5 flex md:flex-col gap-3 justify-center">
                  <button
                    onClick={() => handleApprove(order.id)}
                    disabled={isPending}
                    className="flex-1 md:flex-none flex items-center justify-center gap-2 py-3 rounded-xl bg-green-500/10 text-green-400 hover:bg-green-500/20 border border-green-500/20 transition-all font-bold"
                  >
                    <Check className="w-4 h-4" /> Approve
                  </button>
                  <button
                    onClick={() => openRejectModal(order)}
                    disabled={isPending}
                    className="flex-1 md:flex-none flex items-center justify-center gap-2 py-3 rounded-xl bg-red-500/10 text-red-400 hover:bg-red-500/20 border border-red-500/20 transition-all font-bold"
                  >
                    <X className="w-4 h-4" /> Reject
                  </button>
                </div>
              </div>
            </Card>
          ))}
        </div>
      )}

      <Dialog open={isRejectModalOpen} onOpenChange={setIsRejectModalOpen}>
        <DialogContent className="bg-secondary border-white/10 text-white">
          <DialogHeader>
            <DialogTitle>Reject Submission</DialogTitle>
            <DialogDescription>Please provide a reason for the user.</DialogDescription>
          </DialogHeader>
          <textarea
            value={rejectReason}
            onChange={(e) => setRejectReason(e.target.value)}
            placeholder="e.g., Invalid login format, duplicates found..."
            className="w-full h-32 bg-black/20 border border-white/10 rounded-lg p-3 text-white focus:outline-none focus:border-red-500/50"
          />
          <button
            onClick={handleReject}
            disabled={!rejectReason}
            className="w-full py-3 bg-red-500 text-white rounded-xl font-bold hover:bg-red-600 disabled:opacity-50"
          >
            Confirm Rejection
          </button>
        </DialogContent>
      </Dialog>
    </div>
  );
}

function ClockIcon(props: any) {
  return (
    <svg
      {...props}
      xmlns="http://www.w3.org/2000/svg"
      width="24"
      height="24"
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth="2"
      strokeLinecap="round"
      strokeLinejoin="round"
    >
      <circle cx="12" cy="12" r="10" />
      <polyline points="12 6 12 12 16 14" />
    </svg>
  )
}
