/// <reference types="vite/client" />
export const tour = import.meta.env.MODE === "tour";
type Reports = Record<string, unknown>;
const cache = new Map<string, Promise<Reports>>();
export async function snapshot<T>(path: string): Promise<T> {
  const [name, query] = path.split("?");
  const params = new URLSearchParams(query);
  const store = params.get("store");
  if (name === "inventory") params.delete("store");
  if (!cache.has(name)) {
    const request = fetch("./reports/" + name + ".json")
      .then((r) => {
        if (!r.ok) throw Error("Report unavailable");
        return r.json();
      })
      .catch((e) => {
        cache.delete(name);
        throw e;
      });
    cache.set(name, request);
  }
  const result = (await cache.get(name)!)[params.toString()];
  if (!result)
    throw Error("This combination is unavailable in the public snapshot.");
  if (name === "inventory" && store && Array.isArray(result))
    return result.filter((row) => row.store === store) as T;
  return result as T;
}
