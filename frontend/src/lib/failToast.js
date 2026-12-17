import { toast } from "sonner";
import { errorText } from "@/lib/api";

// a failed action as a toast: plain words, with "try again" when the action can simply be repeated
export const failToast = (e, retry) => toast(errorText(e), retry ? { action: { label: "try again", onClick: retry } } : undefined);
