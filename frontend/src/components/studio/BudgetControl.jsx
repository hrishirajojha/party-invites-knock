import { useEffect, useState } from "react";
import { toast } from "sonner";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { api } from "@/lib/api";
import { failToast } from "@/lib/failToast";
import { STUDIO } from "@/constants/testIds";

// The whole app's daily allowance of new inspiration artwork (invites per day, all visitors together).
export const BudgetControl = ({ token }) => {
  const qc = useQueryClient();
  const headers = { "X-Studio-Token": token };
  const { data } = useQuery({ queryKey: ["inspo-budget"], queryFn: async () => (await api.get("/studio/inspo-settings", { headers })).data });
  const [value, setValue] = useState("");
  useEffect(() => { if (data) setValue(String(data.daily_budget)); }, [data]);
  const save = async () => {
    try {
      qc.setQueryData(["inspo-budget"], (await api.put("/studio/inspo-settings", { daily_budget: Number(value) }, { headers })).data);
      toast.success("daily budget saved");
    } catch (e) { failToast(e); }
  };
  if (!data) return null;
  return (
    <div className="s-row budget-row">
      <label className="mono-label" htmlFor="inspo-budget">new artwork for all visitors, invites per day</label>
      <input id="inspo-budget" className="ink-input budget-input" type="number" min="0" value={value} onChange={(e) => setValue(e.target.value)}
        data-testid={STUDIO.budgetInput} />
      <button type="button" className="pill" onClick={save} disabled={value === "" || Number(value) === data.daily_budget} data-testid={STUDIO.budgetSave}>save</button>
      <span className="mono-label" data-testid={STUDIO.budgetUsed}>{data.used_today} used today</span>
    </div>
  );
};
