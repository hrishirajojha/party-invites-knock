import { useQuery } from "@tanstack/react-query";
import { api } from "@/lib/api";
import { failToast } from "@/lib/failToast";
import { useHostApi } from "@/lib/host";

export const useParty = (id) => {
  const hostApi = useHostApi();
  return useQuery({
    queryKey: ["party", id],
    enabled: !!id,
    refetchInterval: 15000,
    retry: false,
    queryFn: async () => (await hostApi("get", `/manage/${id}`)).data,
  });
};

export const useCsv = () => {
  const hostApi = useHostApi();
  const run = async (id, headers = {}) => {
    try {
      const opts = { headers, responseType: "blob" };
      const { data } = headers["X-Manage-Token"] ? await api.get(`/manage/${id}/guests.csv`, opts) : await hostApi("get", `/manage/${id}/guests.csv`, opts);
      const url = URL.createObjectURL(data);
      Object.assign(document.createElement("a"), { href: url, download: `guests-${id}.csv` }).click();
      URL.revokeObjectURL(url);
    } catch (e) { failToast(e, () => run(id, headers)); }
  };
  return run;
};
