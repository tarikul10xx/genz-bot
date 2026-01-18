import { useCategories } from "@/hooks/use-categories";
import { useCreateOrder } from "@/hooks/use-orders";
import { useState } from "react";
import { motion } from "framer-motion";
import { Card } from "@/components/ui/card";
import { Check, X, Info, ChevronRight, UploadCloud } from "lucide-react";
import { useToast } from "@/hooks/use-toast";
import { z } from "zod";
import { api } from "@shared/routes";
import { useLocation } from "wouter";

export default function Sell() {
  const { data: categories, isLoading } = useCategories();
  const { mutate: createOrder, isPending } = useCreateOrder();
  const { toast } = useToast();
  const [, setLocation] = useLocation();

  const [selectedCategory, setSelectedCategory] = useState<number | null>(null);
  const [selectedSubcategory, setSelectedSubcategory] = useState<number | null>(null);
  const [fileContent, setFileContent] = useState("");

  const activeCategory = categories?.find(c => c.id === selectedCategory);
  const activeSubcategory = activeCategory?.subcategories.find(s => s.id === selectedSubcategory);

  const handleSubmit = () => {
    if (!selectedSubcategory || !fileContent.trim()) return;

    // Basic client-side validation for subcategory active status
    if (!activeSubcategory?.isActiveToday) {
      toast({
        variant: "destructive",
        title: "Currently Unavailable",
        description: "This item is not being accepted today."
      });
      return;
    }

    createOrder({
      subcategoryId: selectedSubcategory,
      fileContent: fileContent,
      userId: 1, // Will be overridden by session in backend in real auth
    }, {
      onSuccess: () => {
        toast({
          title: "Submitted Successfully",
          description: "Your file is under review. Balance will be updated upon approval.",
        });
        setLocation("/");
      },
      onError: (err) => {
        toast({
          variant: "destructive",
          title: "Submission Failed",
          description: err.message,
        });
      }
    });
  };

  if (isLoading) return <div className="p-10 text-center animate-pulse text-white/50">Loading rates...</div>;

  return (
    <div className="max-w-4xl mx-auto space-y-8 animate-in slide-in-from-bottom-4 duration-500">
      <header>
        <h1 className="text-3xl font-display font-bold text-white mb-2">Sell Assets</h1>
        <p className="text-white/50">Upload your logs/files securely and get paid.</p>
      </header>

      {/* Step 1: Category Selection */}
      <section>
        <h3 className="text-lg font-semibold text-white mb-4 flex items-center gap-2">
          <span className="w-6 h-6 rounded-full bg-primary text-primary-foreground flex items-center justify-center text-xs">1</span>
          Choose Category
        </h3>
        <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
          {categories?.map((cat) => (
            <button
              key={cat.id}
              onClick={() => { setSelectedCategory(cat.id); setSelectedSubcategory(null); }}
              className={`p-4 rounded-xl border text-left transition-all duration-200 ${
                selectedCategory === cat.id 
                  ? 'bg-white text-black border-white shadow-lg shadow-white/10 scale-[1.02]' 
                  : 'bg-secondary/30 border-white/5 text-white hover:bg-secondary/50'
              }`}
            >
              <h4 className="font-bold">{cat.name}</h4>
              <p className={`text-xs mt-1 ${selectedCategory === cat.id ? 'text-black/60' : 'text-white/40'}`}>
                {cat.subcategories.length} variants
              </p>
            </button>
          ))}
        </div>
      </section>

      {/* Step 2: Subcategory Selection */}
      {selectedCategory && (
        <motion.section initial={{ opacity: 0, y: 10 }} animate={{ opacity: 1, y: 0 }}>
          <h3 className="text-lg font-semibold text-white mb-4 flex items-center gap-2">
            <span className="w-6 h-6 rounded-full bg-primary text-primary-foreground flex items-center justify-center text-xs">2</span>
            Select Type
          </h3>
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            {activeCategory?.subcategories.map((sub) => (
              <button
                key={sub.id}
                disabled={!sub.isActiveToday}
                onClick={() => setSelectedSubcategory(sub.id)}
                className={`relative p-5 rounded-xl border text-left transition-all flex justify-between items-center group ${
                  selectedSubcategory === sub.id
                    ? 'bg-primary/10 border-primary ring-1 ring-primary'
                    : 'bg-secondary/20 border-white/5 hover:border-white/10'
                } ${!sub.isActiveToday ? 'opacity-50 cursor-not-allowed grayscale' : ''}`}
              >
                <div>
                  <h4 className="font-bold text-white text-lg">{sub.name}</h4>
                  <p className="text-sm text-white/50 mt-1">Rate: <span className="text-green-400 font-mono font-bold">${sub.rate}</span> / unit</p>
                </div>
                
                {!sub.isActiveToday ? (
                  <span className="px-3 py-1 rounded-full bg-red-500/20 text-red-400 text-xs font-bold border border-red-500/20">
                    OFF
                  </span>
                ) : (
                  <div className={`w-6 h-6 rounded-full border flex items-center justify-center ${selectedSubcategory === sub.id ? 'bg-primary border-primary text-black' : 'border-white/20'}`}>
                    {selectedSubcategory === sub.id && <Check className="w-4 h-4" />}
                  </div>
                )}
              </button>
            ))}
          </div>
        </motion.section>
      )}

      {/* Step 3: Input */}
      {selectedSubcategory && activeSubcategory && (
        <motion.section initial={{ opacity: 0, y: 10 }} animate={{ opacity: 1, y: 0 }} className="space-y-6">
          <div className="bg-blue-500/10 border border-blue-500/20 rounded-xl p-4 flex gap-3 items-start">
            <Info className="w-5 h-5 text-blue-400 flex-shrink-0 mt-0.5" />
            <div>
              <h4 className="font-bold text-blue-400 text-sm">Format Instruction</h4>
              <p className="text-sm text-blue-300/80 mt-1 font-mono bg-black/20 p-2 rounded-lg inline-block">
                {activeSubcategory.formatInstruction || "email:password:recovery"}
              </p>
            </div>
          </div>

          <div>
             <h3 className="text-lg font-semibold text-white mb-4 flex items-center gap-2">
              <span className="w-6 h-6 rounded-full bg-primary text-primary-foreground flex items-center justify-center text-xs">3</span>
              Paste Data
            </h3>
            <textarea
              value={fileContent}
              onChange={(e) => setFileContent(e.target.value)}
              placeholder={`Example:\nuser1@gmail.com:pass123:recov1\nuser2@gmail.com:pass456:recov2`}
              className="w-full h-64 bg-secondary/50 border border-white/10 rounded-xl p-4 font-mono text-sm text-white focus:outline-none focus:border-primary/50 focus:ring-1 focus:ring-primary/50 transition-all resize-none"
            />
            <div className="flex justify-between items-center mt-2 text-sm text-white/40">
              <span>Lines: {fileContent.trim() ? fileContent.trim().split('\n').length : 0}</span>
              <span>Est. Value: <span className="text-green-400 font-bold">${((fileContent.trim() ? fileContent.trim().split('\n').length : 0) * activeSubcategory.rate).toFixed(2)}</span></span>
            </div>
          </div>

          <button
            onClick={handleSubmit}
            disabled={isPending || !fileContent.trim()}
            className="w-full py-4 rounded-xl bg-white text-black font-bold text-lg hover:bg-white/90 disabled:opacity-50 disabled:cursor-not-allowed transition-all shadow-xl shadow-white/5 flex items-center justify-center gap-2"
          >
            {isPending ? (
              "Submitting..."
            ) : (
              <>
                <UploadCloud className="w-5 h-5" />
                Submit for Review
              </>
            )}
          </button>
        </motion.section>
      )}
    </div>
  );
}
