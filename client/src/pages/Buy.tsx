import { useShopProducts, useBuyProduct } from "@/hooks/use-shop";
import { useMe } from "@/hooks/use-users";
import { useState } from "react";
import { Card, CardContent } from "@/components/ui/card";
import { ShoppingCart, Check, AlertCircle } from "lucide-react";
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogDescription } from "@/components/ui/dialog";
import { useToast } from "@/hooks/use-toast";
import { motion } from "framer-motion";

export default function Buy() {
  const { data: products, isLoading } = useShopProducts();
  const { data: user } = useMe();
  const { mutate: buyProduct, isPending } = useBuyProduct();
  const { toast } = useToast();

  const [selectedProduct, setSelectedProduct] = useState<any>(null);
  const [quantity, setQuantity] = useState(1);
  const [isModalOpen, setIsModalOpen] = useState(false);

  const handleBuyClick = (product: any) => {
    setSelectedProduct(product);
    setQuantity(1);
    setIsModalOpen(true);
  };

  const confirmPurchase = () => {
    if (!selectedProduct) return;

    buyProduct({
      productId: selectedProduct.id,
      quantity: quantity
    }, {
      onSuccess: () => {
        setIsModalOpen(false);
        toast({
          title: "Purchase Successful!",
          description: "Your accounts have been delivered to your email/profile.",
          className: "bg-green-500/10 border-green-500/20 text-green-500",
        });
      },
      onError: (err) => {
        toast({
          variant: "destructive",
          title: "Purchase Failed",
          description: err.message
        });
      }
    });
  };

  const totalCost = selectedProduct ? selectedProduct.price * quantity : 0;
  const canAfford = user ? user.balance >= totalCost : false;

  if (isLoading) return <div className="p-10 text-center animate-pulse text-white/50">Loading shop...</div>;

  return (
    <div className="space-y-8 animate-in fade-in duration-500">
      <header>
        <h1 className="text-3xl font-display font-bold text-white mb-2">Buy Premium Accounts</h1>
        <p className="text-white/50">Instant delivery. Highest quality guaranteed.</p>
      </header>

      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
        {products?.map((product: any) => (
          <motion.div 
            key={product.id}
            whileHover={{ y: -5 }}
            className="h-full"
          >
            <Card className="h-full bg-secondary/30 border-white/5 hover:border-white/10 transition-colors flex flex-col justify-between">
              <CardContent className="pt-6">
                <div className="w-12 h-12 rounded-xl bg-gradient-to-br from-blue-500/20 to-purple-500/20 flex items-center justify-center mb-4 text-blue-400">
                  <ShoppingCart className="w-6 h-6" />
                </div>
                <h3 className="text-xl font-bold text-white mb-2 font-display">{product.name}</h3>
                <div className="flex items-baseline gap-1 mb-4">
                  <span className="text-2xl font-bold text-green-400">${product.price.toFixed(2)}</span>
                  <span className="text-white/40 text-sm">/ unit</span>
                </div>
                {product.stock !== undefined && (
                   <p className="text-sm text-white/50 mb-4 flex items-center gap-2">
                     <span className={`w-2 h-2 rounded-full ${product.stock > 0 ? 'bg-green-500' : 'bg-red-500'}`}></span>
                     {product.stock} in stock
                   </p>
                )}
              </CardContent>
              <div className="p-6 pt-0">
                <button
                  onClick={() => handleBuyClick(product)}
                  className="w-full py-3 rounded-xl bg-white/5 border border-white/10 text-white hover:bg-white hover:text-black hover:border-white transition-all font-semibold"
                >
                  Purchase Now
                </button>
              </div>
            </Card>
          </motion.div>
        ))}
      </div>

      <Dialog open={isModalOpen} onOpenChange={setIsModalOpen}>
        <DialogContent className="bg-secondary border-white/10 text-white sm:rounded-2xl">
          <DialogHeader>
            <DialogTitle className="font-display text-xl">Confirm Purchase</DialogTitle>
            <DialogDescription className="text-white/50">
              You are about to buy {selectedProduct?.name}.
            </DialogDescription>
          </DialogHeader>

          <div className="space-y-6 py-4">
            <div className="space-y-2">
              <label className="text-sm font-medium text-white/70">Quantity</label>
              <input
                type="number"
                min="1"
                value={quantity}
                onChange={(e) => setQuantity(Math.max(1, parseInt(e.target.value) || 1))}
                className="w-full bg-black/20 border border-white/10 rounded-lg p-3 text-white focus:outline-none focus:border-white/30"
              />
            </div>

            <div className="bg-black/20 rounded-xl p-4 space-y-2">
              <div className="flex justify-between text-sm">
                <span className="text-white/50">Unit Price</span>
                <span className="text-white">${selectedProduct?.price.toFixed(2)}</span>
              </div>
              <div className="flex justify-between text-lg font-bold pt-2 border-t border-white/5">
                <span className="text-white">Total</span>
                <span className="text-green-400">${totalCost.toFixed(2)}</span>
              </div>
            </div>

            {!canAfford && (
              <div className="flex items-center gap-2 text-red-400 text-sm bg-red-500/10 p-3 rounded-lg">
                <AlertCircle className="w-4 h-4" />
                Insufficient balance. Please deposit funds.
              </div>
            )}
          </div>

          <div className="flex gap-3">
            <button 
              onClick={() => setIsModalOpen(false)}
              className="flex-1 py-3 rounded-xl bg-white/5 hover:bg-white/10 transition-colors"
            >
              Cancel
            </button>
            <button
              onClick={confirmPurchase}
              disabled={isPending || !canAfford}
              className="flex-1 py-3 rounded-xl bg-white text-black font-bold hover:bg-white/90 disabled:opacity-50 disabled:cursor-not-allowed transition-all"
            >
              {isPending ? "Processing..." : "Confirm Pay"}
            </button>
          </div>
        </DialogContent>
      </Dialog>
    </div>
  );
}
