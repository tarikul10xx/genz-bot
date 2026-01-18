import { useCategories, useToggleSubcategoryToday, useCreateCategory, useCreateSubcategory } from "@/hooks/use-categories";
import { useState } from "react";
import { Card, CardContent } from "@/components/ui/card";
import { Switch } from "@/components/ui/switch";
import { Plus, ChevronDown, ChevronRight, Settings } from "lucide-react";
import { Dialog, DialogContent, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { insertCategorySchema, insertSubcategorySchema } from "@shared/schema";
import { Form, FormControl, FormField, FormItem, FormLabel, FormMessage } from "@/components/ui/form";
import { Input } from "@/components/ui/input";
import { Button } from "@/components/ui/button";

export default function AdminRates() {
  const { data: categories, isLoading } = useCategories();
  const { mutate: toggleToday } = useToggleSubcategoryToday();
  const [expandedCats, setExpandedCats] = useState<number[]>([]);
  const [createType, setCreateType] = useState<"category" | "subcategory" | null>(null);
  const [targetCatId, setTargetCatId] = useState<number | null>(null);

  const toggleExpand = (id: number) => {
    setExpandedCats(prev => 
      prev.includes(id) ? prev.filter(c => c !== id) : [...prev, id]
    );
  };

  if (isLoading) return <div className="p-10 text-center animate-pulse text-white/50">Loading rates...</div>;

  return (
    <div className="space-y-8 animate-in fade-in duration-500">
      <header className="flex justify-between items-center">
        <div>
          <h1 className="text-3xl font-display font-bold text-white mb-2">Sell Rates & Availability</h1>
          <p className="text-white/50">Toggle what you are buying today.</p>
        </div>
        <button 
          onClick={() => setCreateType("category")}
          className="px-4 py-2 bg-white text-black rounded-lg font-bold flex items-center gap-2 hover:bg-white/90"
        >
          <Plus className="w-4 h-4" /> New Category
        </button>
      </header>

      <div className="grid gap-4">
        {categories?.map((cat) => (
          <div key={cat.id} className="bg-secondary/30 border border-white/5 rounded-2xl overflow-hidden">
            <div 
              className="p-4 flex items-center justify-between cursor-pointer hover:bg-white/5 transition-colors"
              onClick={() => toggleExpand(cat.id)}
            >
              <div className="flex items-center gap-3">
                <div className={`p-1 rounded-full bg-white/10 ${expandedCats.includes(cat.id) ? 'rotate-90' : ''} transition-transform`}>
                   <ChevronRight className="w-4 h-4 text-white" />
                </div>
                <h3 className="font-bold text-lg text-white">{cat.name}</h3>
                <span className="text-xs px-2 py-0.5 rounded-full bg-white/10 text-white/60">
                  {cat.subcategories.length} items
                </span>
              </div>
              <button 
                onClick={(e) => { e.stopPropagation(); setTargetCatId(cat.id); setCreateType("subcategory"); }}
                className="text-xs font-bold text-primary hover:text-white px-3 py-1.5 rounded-lg border border-primary/20 hover:bg-primary/20 transition-all"
              >
                + Add Item
              </button>
            </div>

            {expandedCats.includes(cat.id) && (
              <div className="border-t border-white/5 bg-black/20 p-2">
                {cat.subcategories.length === 0 ? (
                  <p className="text-center py-4 text-white/30 text-sm">No items in this category.</p>
                ) : (
                  <div className="grid gap-2">
                    {cat.subcategories.map((sub) => (
                      <div key={sub.id} className="flex items-center justify-between p-3 rounded-xl hover:bg-white/5 transition-colors group">
                        <div className="flex items-center gap-4">
                          <div className={`w-2 h-2 rounded-full ${sub.isActiveToday ? 'bg-green-500' : 'bg-red-500'}`} />
                          <div>
                            <p className="font-bold text-white text-sm">{sub.name}</p>
                            <p className="text-xs text-white/40 font-mono">${sub.rate}/unit</p>
                          </div>
                        </div>
                        <div className="flex items-center gap-4">
                          <span className={`text-xs font-bold ${sub.isActiveToday ? 'text-green-400' : 'text-white/30'}`}>
                            {sub.isActiveToday ? 'ACTIVE' : 'OFF'}
                          </span>
                          <Switch 
                            checked={sub.isActiveToday!}
                            onCheckedChange={(checked) => toggleToday({ id: sub.id, isActiveToday: checked })}
                          />
                        </div>
                      </div>
                    ))}
                  </div>
                )}
              </div>
            )}
          </div>
        ))}
      </div>

      <CreateDialog 
        type={createType} 
        open={!!createType} 
        onClose={() => { setCreateType(null); setTargetCatId(null); }}
        categoryId={targetCatId}
      />
    </div>
  );
}

function CreateDialog({ type, open, onClose, categoryId }: any) {
  const { mutate: createCategory } = useCreateCategory();
  const { mutate: createSubcategory } = useCreateSubcategory();
  
  const catForm = useForm({ resolver: zodResolver(insertCategorySchema) });
  const subForm = useForm({ 
    resolver: zodResolver(insertSubcategorySchema),
    defaultValues: { categoryId: categoryId || 0, rate: 0, name: "", formatInstruction: "email:pass" }
  });

  const onSubmitCat = (data: any) => {
    createCategory(data, { onSuccess: onClose });
  };

  const onSubmitSub = (data: any) => {
    // Force category ID from prop
    createSubcategory({ ...data, categoryId }, { onSuccess: onClose });
  };

  return (
    <Dialog open={open} onOpenChange={onClose}>
      <DialogContent className="bg-secondary border-white/10 text-white">
        <DialogHeader>
          <DialogTitle>{type === 'category' ? 'New Category' : 'New Rate Item'}</DialogTitle>
        </DialogHeader>

        {type === 'category' ? (
          <Form {...catForm}>
            <form onSubmit={catForm.handleSubmit(onSubmitCat)} className="space-y-4">
              <FormField
                control={catForm.control}
                name="name"
                render={({ field }) => (
                  <FormItem>
                    <FormLabel>Name</FormLabel>
                    <FormControl>
                      <Input {...field} className="bg-black/20 border-white/10" />
                    </FormControl>
                    <FormMessage />
                  </FormItem>
                )}
              />
              <Button type="submit" className="w-full bg-white text-black hover:bg-white/90">Create</Button>
            </form>
          </Form>
        ) : (
          <Form {...subForm}>
            <form onSubmit={subForm.handleSubmit(onSubmitSub)} className="space-y-4">
              <FormField
                control={subForm.control}
                name="name"
                render={({ field }) => (
                  <FormItem>
                    <FormLabel>Name</FormLabel>
                    <FormControl><Input {...field} className="bg-black/20 border-white/10" /></FormControl>
                    <FormMessage />
                  </FormItem>
                )}
              />
              <FormField
                control={subForm.control}
                name="rate"
                render={({ field }) => (
                  <FormItem>
                    <FormLabel>Rate ($)</FormLabel>
                    <FormControl>
                      <Input 
                        type="number" 
                        step="0.01" 
                        {...field} 
                        onChange={e => field.onChange(parseFloat(e.target.value))} 
                        className="bg-black/20 border-white/10" 
                      />
                    </FormControl>
                    <FormMessage />
                  </FormItem>
                )}
              />
               <FormField
                control={subForm.control}
                name="formatInstruction"
                render={({ field }) => (
                  <FormItem>
                    <FormLabel>Format Instruction</FormLabel>
                    <FormControl><Input {...field} className="bg-black/20 border-white/10" placeholder="email:pass:recovery" /></FormControl>
                    <FormMessage />
                  </FormItem>
                )}
              />
              <Button type="submit" className="w-full bg-white text-black hover:bg-white/90">Create Item</Button>
            </form>
          </Form>
        )}
      </DialogContent>
    </Dialog>
  );
}
