import { useQuery } from "@tanstack/react-query";
import { toast } from "sonner";
import { api, errorText } from "@/lib/api";
import { useHostApi } from "@/lib/host";

export const useParty = (id) => {
  const hostApi = useHostApi();
  return useQuery({
    queryKey: ["party", id],
    refetchInterval: 15000,
    retry: false,
    queryFn: async () => (await hostApi("get", `/manage/${id}`)).data,
  });
};

export const useCsv = () => {
  const hostApi = useHostApi();
  return async (id, headers = {}) => {
    try {
      const opts = { headers, responseType: "blob" };
      const { data } = headers["X-Manage-Token"] ? await api.get(`/manage/${id}/guests.csv`, opts) : await hostApi("get", `/manage/${id}/guests.csv`, opts);
      const url = URL.createObjectURL(data);
      Object.assign(document.createElement("a"), { href: url, download: `guests-${id}.csv` }).click();
      URL.revokeObjectURL(url);
    } catch (e) { toast.error(errorText(e)); }
  };
};
